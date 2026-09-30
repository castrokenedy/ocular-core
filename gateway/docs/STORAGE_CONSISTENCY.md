# OCULAR Gateway — Consistência entre PostgreSQL e Object Storage

Estado: **implementado e testado** (Sprint 04C) em `app/services/dicom_ingestion.py`.

## 1. O problema

PostgreSQL e S3/MinIO não têm transação distribuída. Qualquer ordem ingênua deixa uma janela
de inconsistência:

| Ordem ingênua | Falha no meio | Resultado |
| --- | --- | --- |
| DB "stored" → upload | upload falha | **DB diz que o arquivo existe, mas o objeto não existe** |
| upload → DB | commit falha | objeto órfão; e se o commit *na verdade* aconteceu (commit ambíguo), apagar o objeto destrói um original confirmado |

## 2. Estratégia: intenção no banco antes do objeto (`pending → stored`)

```
TX A  ── Study/Series (ON CONFLICT) + linha da Instance com
         storage_status='pending', sha256, size_bytes, storage_path=<chave nova>   COMMIT
  │
  ▼
upload write-once  (If-None-Match: *, x-amz-checksum-sha256 verificado pelo servidor,
  │                 HEAD confere checksum/tamanho; read-back opcional)
  ▼
TX B  ── UPDATE … SET storage_status='stored' WHERE storage_status='pending' RETURNING
         + instance_count, evento imaging.instance.stored, job, auditoria          COMMIT
```

Invariantes:

1. **A linha sempre existe antes do objeto.** O pipeline nunca produz objeto sem linha (órfão).
2. **`stored` só depois do objeto verificado.** O banco nunca afirma um objeto que não existe:
   uma linha `pending` significa explicitamente "ainda não confirmado". As consultas mostram o
   status; consumidores (viewer, worker) devem considerar apenas `stored`.
3. **O pipeline nunca apaga objetos.** Não existe caminho de erro que chame `delete`
   (`test_reconciliation_completes_verified_intents_and_never_deletes`, `SpyStorage`). O usuário
   MinIO do Gateway nem tem permissão de delete; o bucket é versionado.
4. **A chave é alocada uma única vez** (UUID novo em TX A) e fica gravada na linha. Retentativas
   reutilizam a mesma chave, então o upload é idempotente (bytes idênticos → sucesso).
5. **Efeitos colaterais exatamente uma vez**: só quem executa a transição `pending → stored`
   (UPDATE condicional) cria o job, o evento `imaging.instance.stored` e incrementa
   `instance_count`. Finalizadores concorrentes perdem a corrida e respondem como replay.

## 3. Cenários de falha

| Falha | Estado resultante | Recuperação | Teste |
| --- | --- | --- | --- |
| Storage indisponível no upload | linha `pending`, sem objeto; erro `STORAGE_UNAVAILABLE` (503) | reenviar o **mesmo** arquivo retoma a intenção (mesma chave) | `test_storage_failure_leaves_a_pending_intent_and_retry_completes_it` |
| Commit de TX B falha (DB caiu após o upload) | objeto presente e verificado, linha `pending` | reenviar o arquivo, **ou** `reconcile-imaging` | `test_database_failure_after_upload_is_healed_by_retry`, `test_reconciliation_completes_verified_intents_and_never_deletes` |
| Commit de TX B ambíguo (aplicado, mas o cliente viu erro) | linha `stored` | reenvio = replay idempotente; nada é apagado | invariante 3 |
| Arquivo alterado entre hash e upload | servidor recusa o checksum (`BadDigest`) → `STORAGE_INTEGRITY_ERROR`; linha `pending`, sem objeto | investigação; reconciliação reporta `missing_object` | `test_wrong_checksum_is_rejected_by_the_server` |
| Read-back diverge (`STORAGE_VERIFY_READBACK=true`) | linha `pending` | investigação | `test_readback_verification_failure_keeps_the_intent_pending` |
| Objeto de uma instância `stored` sumiu (fora do pipeline) | — | o replay do mesmo arquivo **restaura** o objeto (bytes com o mesmo SHA-256) | `test_replay_restores_an_object_that_vanished` |
| Crash do processo em qualquer ponto | um dos estados acima | idem | — |

## 4. Idempotência e conflito (por organização)

| Situação (mesmo `SOPInstanceUID`) | Resposta |
| --- | --- |
| mesmo SHA-256, `stored` | replay: `duplicated: true`, nenhuma linha/evento/job novo |
| mesmo SHA-256, `pending` | retoma a intenção existente (upload idempotente + TX B) |
| SHA-256 diferente | `DICOM_INSTANCE_CONFLICT` (409); original intocado; evento `imaging.instance.conflict` + auditoria; o Study/Series criados pela tentativa sofrem rollback |
| linha legada sem `sha256` (escrita pelo frontend) | `DICOM_INSTANCE_CONFLICT` com `reason=legacy_row_without_checksum` (não dá para provar igualdade) |
| `SeriesInstanceUID` já pertence a outro Study | `DICOM_SERIES_CONFLICT` (409) |

A unicidade é garantida pelo **banco** (`imaging_studies_uid_uniq`, `imaging_series_uid_uniq`,
`imaging_instances_sop_uniq`, todos `(organization_id, <UID>)`) com
`INSERT … ON CONFLICT DO NOTHING RETURNING`; não há SELECT-antes-do-INSERT. Provas de
concorrência: 10 ingestões paralelas do mesmo arquivo → 1 instância, 1 job, 1 evento; 8
instâncias paralelas da mesma série → 1 study, 1 series, `instance_count = 8`
(`test_concurrent_ingestion_*`, também contra MinIO em `test_imaging_integration.py`).

## 5. Reconciliação

`DicomIngestionService.reconcile_pending(org, older_than=15 min)` — CLI
`python -m app.cli reconcile-imaging --org-id <uuid>`:

| Intenção `pending` mais velha que a janela | Ação |
| --- | --- |
| objeto existe e o SHA-256 (relido do storage) confere | conclui (`pending → stored`, job, evento) — `completed` |
| objeto não existe | **só reporta** (`missing_object`); o reenvio do arquivo resolve |
| objeto existe com outro conteúdo | **só reporta** (`checksum_mismatch`), log de erro; investigação humana |

A janela de carência evita concorrer com uma ingestão ainda em andamento. Nada é apagado nem
reescrito. Rodar de novo é idempotente.

## 6. Evolução (não implementado nesta sprint)

- **Job periódico** de reconciliação (worker) por organização, com métrica de intenções
  `pending` antigas e alerta.
- **Estado `abandoned`** para intenções `missing_object` antigas (hoje ficam `pending` e
  bloqueiam o mesmo SOP com outro conteúdo — conservador por design).
- **Varredura de órfãos** (objeto sem linha) por prefixo `organizations/{org}/`: o pipeline não
  os produz, mas ferramentas externas podem. Reportar, nunca apagar automaticamente.
- **Object Lock / retenção** (S3 compliance mode) para originais em produção; lifecycle apenas
  para derivados.
- Upload multipart para arquivos grandes (hoje PUT único; limite do S3: 5 GiB, limite do
  Gateway: 4 GiB) e upload direto do connector por URL pré-assinada (a chave e a intenção são
  criadas pelo Gateway antes; `complete` executa a TX B).

## 7. Supabase (quando o Imaging Core for migrado)

- `imaging_series_uid_uniq` é novo: se existirem séries com o mesmo `SeriesInstanceUID` na mesma
  organização, a criação falha — auditar e reconciliar antes (`scripts/audit_schema` ainda não
  cobre as tabelas de imagem; ver débitos).
- Linhas existentes têm `storage_status = NULL` (objeto no Supabase Storage, fora deste
  protocolo) e `sha256 = NULL`; ficam intocadas e, por não terem checksum, nunca são tratadas
  como replay.
