# OCULAR Connector — Resiliência offline

**Invariante:** um exame que recebeu `C-STORE Success` está em disco (arquivo com `fsync`,
rename atômico, diretório com `fsync`) **e** registrado num commit SQLite `synchronous=FULL`.
Nada depois disso — queda de internet, Gateway fora, reinício do processo, do container ou da
VM — pode fazê-lo desaparecer.

## 1. Caminho até o ACK

```
associação aceita (Called AE = nosso, Calling AE autorizado)
  → tamanho ≤ CONNECTOR_MAX_INSTANCE_BYTES e disco livre - tamanho ≥ CONNECTOR_MIN_FREE_DISK_BYTES
  → parse read-only (UIDs presentes/válidos, SOPInstanceUID = AffectedSOPInstanceUID)
  → SHA-256 dos bytes exatos a gravar
  → BEGIN IMMEDIATE: idempotência por SOP + linha RECEIVING (intenção)            COMMIT
  → spool/{uuid}/original.dcm.partial → write → flush → fsync → rename → fsync(dir)
  → RECEIVING → STORED                                                            COMMIT
  → 0x0000 Success         ← único caminho para Success; a nuvem não participa
```

| Status DIMSE | Quando |
| --- | --- |
| `0x0000` Success | armazenado; duplicata local (mesmo SOP + SHA); conflito guardado em quarentena |
| `0xA700` Refused: Out of Resources | disco abaixo do limite, `ENOSPC`, instância acima do limite |
| `0xC000` Error: Cannot Understand | DICOM ilegível ou UIDs ausentes/inválidos/inconsistentes (cópia vai para a quarentena para diagnóstico) |
| `0x0110` Processing Failure | qualquer outra falha de persistência (I/O, SQLite) ou exceção inesperada |

Em falha, o item vira `ABORTED`, o parcial é removido e o equipamento mantém sua cópia e
tenta de novo. Provas: `test_success_is_only_returned_after_fsync_rename_and_commit` (ordem
fsync → rename → commit → ACK), `test_durable_write_failure_never_returns_success`
(fsync falhando → `0x0110`, nada `STORED`), `test_disk_below_threshold_refuses_with_out_of_resources`.

## 2. Estados

```
RECEIVING ──▶ STORED ──▶ UPLOADING ──▶ SYNCED ──(retenção)──▶ PURGED
    │            ▲  │          │
    ▼            │  └──────────┴──▶ RETRY (backoff) ──▶ UPLOADING
 ABORTED         └── (restart: UPLOADING volta a STORED)
                         qualquer ──▶ QUARANTINED (motivo técnico, arquivo preservado)
```

`QUEUED` da proposta original corresponde a `STORED` (primeira tentativa) e `RETRY`
(tentativas seguintes com `next_attempt_at`).

## 3. Recuperação após crash (startup, antes de aceitar associações)

| Encontrado | Ação |
| --- | --- |
| `*.partial` | apagado (nunca foi confirmado) |
| `RECEIVING` + arquivo completo e válido | `STORED` (a escrita terminou; se o ACK não saiu, o reenvio vira duplicata local) |
| `RECEIVING` sem arquivo | `ABORTED` (nunca confirmado; o equipamento reenvia) |
| `UPLOADING` | `STORED` (upload interrompido; o Gateway é idempotente) |
| `STORED/RETRY/UPLOADING/SYNCED` sem arquivo | `QUARANTINED file_missing` (linha mantida, alerta) |
| hash do arquivo ≠ SQLite | `QUARANTINED checksum_mismatch` |
| arquivo em `spool/` sem linha | **movido** para `quarantine/` + `QUARANTINED orphan_file` |

Nada que possa ser a única cópia de um exame confirmado é apagado. Teste:
`test_recovery_reconciles_sqlite_and_filesystem` (todos os casos + idempotência).

Cenários comprovados:
- **processo morto / connector reiniciado**: `test_state_survives_restart_and_has_no_phi`,
  E2E `test_cloud_offline_to_online_definition_of_done` (passos 8–10);
- **container reiniciado e recriado** (`restart` e `up --force-recreate`): `test_lab_docker.py`
  — o spool vive no volume nomeado `connector-data`;
- **queda de energia**: não é simulável num teste automatizado; a garantia vem de `fsync` do
  arquivo e do diretório, rename atômico e SQLite `synchronous=FULL` em WAL. Depende de o
  disco/hypervisor honrarem `fsync` (evitar cache de escrita sem bateria/volátil).

## 4. Sync, retry e backoff

- O Connector sempre inicia a conexão; a nuvem nunca abre conexão para a clínica.
- Worker único, acordado por um novo C-STORE ou pelo próximo `next_attempt_at`; senão dorme
  `CONNECTOR_SYNC_POLL_SECONDS` (sem busy loop).
- Retry: `delay = min(MAX, BASE · 2^(tentativa-1))`, sorteado em `[delay/2, delay]` (jitter).
  Padrões 2 s → 300 s. `CONNECTOR_SYNC_MAX_ATTEMPTS=0` (padrão) nunca desiste; um limite > 0
  leva o item à quarentena (`sync_attempts_exhausted`), sem apagar.
- Tentativas contam também quando a identidade não pode ser resolvida (Gateway fora antes do
  primeiro contato) — o backoff cresce mesmo sem nenhuma resposta da nuvem.
- Antes de cada upload o arquivo é re-hasheado; divergência → quarentena, nunca envio.

| Resposta | Resultado local |
| --- | --- |
| 201 / 200 (duplicate) | `SYNCED` (+ `remote_instance_id`) |
| sem conexão, timeout, 5xx, 429, 400, 401/403 | `RETRY` com backoff; nuvem `degraded` |
| 409 `DICOM_INSTANCE_CONFLICT` / `DICOM_SERIES_CONFLICT`, 422, 413 | `QUARANTINED gateway:<código>` |

## 5. Idempotência

| Situação | Local | Nuvem |
| --- | --- | --- |
| mesmo SOP, mesmo SHA-256 | Success, **sem nova cópia** | 200 `duplicate`, sem linhas/eventos/jobs novos |
| mesmo SOP, SHA-256 diferente | cópia durável em `quarantine/` (`sop_checksum_conflict`), Success; o primeiro original intocado | 409 → `QUARANTINED gateway:DICOM_INSTANCE_CONFLICT` |
| C-STOREs simultâneos do mesmo SOP | o segundo espera o primeiro terminar e vira duplicata | — |

Justificativa do Success no conflito: os bytes já estão duráveis (em quarentena) e visíveis
para revisão humana; devolver falha faria o equipamento reenviar indefinidamente.

## 6. Disco

`CONNECTOR_MIN_FREE_DISK_BYTES` é verificado a cada C-STORE (espaço livre menos o tamanho do
exame). Abaixo do limite: `0xA700`, log `dicom.store.refused reason=disk_below_threshold` e
`/health/ready` 503 com `checks.disk=below_threshold`.

## 7. Retenção

Padrão: **mantém para sempre**. Com `CONNECTOR_RETENTION_DAYS=N`, o worker (no máximo 1×/hora)
apaga do disco só itens com `state == SYNCED` **e** `synced_at` mais antigo que N dias; a linha
fica como `PURGED` (mantém a idempotência). Itens não sincronizados, em retry ou em quarentena
nunca são apagados. Teste: `test_retention_only_purges_expired_synced_items`.

## 8. Quarentena

Motivos (técnicos, sem PHI): `invalid:<código>`, `sop_checksum_conflict`, `file_missing`,
`checksum_mismatch`, `orphan_file`, `gateway:<código>`, `sync_attempts_exhausted`. O arquivo
fica em `quarantine/{uuid}/` ou no próprio `spool/` (quando o problema foi detectado depois) e
**nunca é apagado automaticamente**. `status` e `/health/ready` mostram a contagem.

## 9. Health

| Endpoint | 200 quando | Observações |
| --- | --- | --- |
| `/health/live` | processo de pé | healthcheck do container |
| `/health/ready` | SQLite ok · spool gravável · disco ≥ limite · listener DIMSE ativo | **a nuvem não entra na prontidão**: `cloud.state` = `connected`/`degraded`/`unknown` é informativo (teste `test_offline_gateway_retries_with_backoff_then_syncs`) |

## 10. Definition of Done (testes)

| Cenário | Teste |
| --- | --- |
| nuvem offline → C-ECHO/C-STORE Success → spool + SQLite → restart → nuvem online → sync automático → Study/Series/Instance no PostgreSQL + objeto no MinIO com o mesmo SHA-256 → reenvio sem duplicação | `tests/test_offline_e2e.py` (processos reais em memória: pynetdicom, uvicorn, PostgreSQL, MinIO) |
| o mesmo, com containers reais, `restart` e `--force-recreate` do Connector | `tests/test_lab_docker.py` (`OCULAR_LAB_E2E=1`) |
