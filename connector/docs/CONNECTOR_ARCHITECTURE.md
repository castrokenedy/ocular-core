# OCULAR Connector — Arquitetura

## 1. Papel e fronteiras

| | Ocular Connector (este projeto) | Ocular Gateway (`../gateway`) |
| --- | --- | --- |
| Onde roda | LAN da clínica (VM/mini-PC/container) | nuvem |
| Entrada | DICOM DIMSE (C-ECHO, C-STORE) — **só LAN** | HTTPS de connectors e admin |
| Estado | SQLite local + arquivos no spool | PostgreSQL + S3/MinIO |
| Conexões | só de **saída** para o Gateway | nunca abre conexão para a clínica |

O Gateway **não** é um SCP DICOM, e o Connector não aplica regra clínica nem faz matching de
paciente. As duas aplicações são independentes: pacotes, dependências, imagens Docker e
testes separados. O Connector não importa código do Gateway.

## 2. Componentes

```
ocular_connector/
  scp.py            pynetdicom AE: Verification SCP + Storage SCP, política de AE Titles
  receiver.py       StoreService — disco, validação, idempotência, escrita durável, status DIMSE
  intake.py         inspeção read-only dos bytes recebidos (UIDs); nada é alterado
  durable.py        temp → write → flush → fsync → rename atômico → fsync(dir)
  spooldb.py        SQLite (WAL, synchronous=FULL, busy_timeout, foreign_keys), estados, métricas
  recovery.py       reconciliação SQLite × filesystem no startup
  gateway_client.py cliente HTTPS (httpx) — identidade + upload
  sync.py           worker de saída, backoff exponencial + jitter, status da nuvem, retenção
  health.py         /health/live, /health/ready (HTTP local, stdlib)
  app.py            wiring e ordem de start/stop; SIGTERM
  devtools.py       DICOM sintético + SCU de teste (C-ECHO/C-STORE)
  cli.py            run · status · generate-test-dicom · echo · send-dicom
```

Modelo de concorrência: o pynetdicom atende cada associação numa thread; o worker de sync é
uma thread; o health é um `ThreadingHTTPServer`. Cada operação abre sua própria conexão
SQLite (seguro entre threads); a exclusão entre escritores é o lock de escrita do SQLite
(`BEGIN IMMEDIATE`).

## 3. DIMSE: AE Title, porta, firewall

- **Called AE Title** (`CONNECTOR_AE_TITLE`) é exigido: uma associação para outro AE é
  rejeitada.
- **Calling AE Titles** autorizados: `CONNECTOR_ALLOWED_CALLING_AETS` (CSV, 1–16 caracteres).
  Qualquer outro recebe A-ASSOCIATE-RJ ("calling AE title not recognised"), com log
  `dicom.association.rejected`. Em staging/produção a lista é **obrigatória** (ou
  `CONNECTOR_ALLOW_ANY_CALLING_AE=true`, decisão explícita).
- **Porta**: `CONNECTOR_DICOM_PORT` (padrão 11112). Firewall: liberar a porta **somente** a
  partir das sub-redes/IPs dos equipamentos; **nunca** publicar na internet nem fazer
  port-forward do roteador. O AE Title não é autenticação forte (DIMSE sem TLS): a proteção
  real é a segmentação da rede. DICOM TLS fica como evolução.
- Até `CONNECTOR_MAX_ASSOCIATIONS` (32) associações simultâneas; acima disso, rejeição
  transitória e o equipamento tenta de novo.
- Contextos de apresentação: `StoragePresentationContexts` do pynetdicom (SOP Classes de
  armazenamento comuns) + as oftálmicas (OPT, OP 8/16 bit, wide field OP, OCT en face,
  OCT B-scan volume analysis, medidas axiais, cálculo de LIO, perimetria estática, mapa de
  espessura, topografia corneana, PDF encapsulado, secondary capture — nomes conferidos no
  dicionário do pydicom), cada uma com **todas** as transfer syntaxes. Dados comprimidos são
  aceitos e guardados como vieram (sem decodificar nem transcodificar).

## 4. O que é guardado — preservação do original

O DIMSE **não transporta um arquivo Part 10**: transporta o *Data Set* codificado na transfer
syntax negociada. O Connector usa `Event.encoded_dataset()` do pynetdicom, que devolve os
bytes do Data Set **exatamente como recebidos na associação**, sem decodificar.

| Parte do arquivo no spool | Origem | Idêntica ao que o equipamento tem? |
| --- | --- | --- |
| Data Set (tudo depois do grupo 0002) | bytes recebidos no DIMSE, inalterados | **sim**, se o equipamento enviou na mesma transfer syntax do seu arquivo (teste `test_received_dataset_bytes_are_preserved_and_file_meta_is_receiver_built`) |
| Preâmbulo + `DICM` + File Meta (grupo 0002) | **gerado pelo receptor**: SOP Class/Instance do request, Transfer Syntax do contexto, Implementation Class UID/Version do pynetdicom | **não**: o header do arquivo original nunca trafega no DIMSE |

Portanto **não afirmamos preservação byte-a-byte do arquivo do equipamento**. Afirmamos:
Data Set recebido inalterado + file meta construído pelo receptor. Nenhuma tag clínica é
modificada, nenhum identificador normalizado, nada anonimizado ou transcodificado. O SHA-256
local é o do arquivo exato do spool, e esse mesmo arquivo é enviado ao Gateway, que recalcula
o hash e o compara (`X-Content-SHA256`) antes de persistir. O ID do objeto na nuvem guarda
esse mesmo SHA-256.

## 5. Spool e SQLite

```
/var/lib/ocular-connector/          (0700, volume persistente)
  spool/{uuid}/original.dcm         originais aceitos (chave = UUID interno, sem PHI)
  quarantine/{uuid}/original.dcm    inválidos, conflitantes, órfãos (nunca apagados automaticamente)
  state/connector.sqlite3 (+ -wal)  estado — única fonte de verdade
```

SQLite: `journal_mode=WAL` (leitores não bloqueiam o escritor), `synchronous=FULL` (commit
em disco antes de retornar, mesmo com queda de energia; `NORMAL` poderia perder os últimos
commits em WAL), `busy_timeout=10000`, `foreign_keys=ON` (`item_events → items`).

Tabela `items`: `id, organization_id, connector_id, local_path, sha256, size_bytes,
study/series/sop_instance_uid, sop_class_uid, transfer_syntax_uid, calling_ae_title, state,
attempt_count, next_attempt_at, last_error_code, quarantine_reason, remote_instance_id,
created_at, stored_at, synced_at, updated_at, purged_at`. **Nada de nome, PatientID ou data de
nascimento** (teste varre o arquivo SQLite em busca dos valores sintéticos). `item_events`
registra cada transição (trilha auditável local). `meta` guarda a identidade
(organização/connector) informada pelo Gateway — **nunca o token**.

Índice único parcial `ux_items_sop_live (sop_instance_uid) WHERE state NOT IN
('QUARANTINED','ABORTED')`: idempotência local garantida pelo banco.

## 6. Protocolo Connector → Gateway

Escolha: **upload HTTPS direto pelo Gateway** (opção A), terminando no mesmo
`DicomIngestionService` da Sprint 04C — um único pipeline.

```
GET  /api/v1/connectors/me               (connector:identify)  → organizationId, connectorId
POST /api/v1/ingestion/dicom-instances   (ingestion:create)
     Authorization: Bearer oc_live_…
     Content-Type: application/dicom      corpo = o arquivo do spool (streaming)
     X-Content-SHA256: <hex>              integridade de transporte (verificada antes de persistir)
     X-Correlation-ID: <item id>          rastreio ponta a ponta (logs, eventos, job)
  201 stored · 200 duplicate · 409 DICOM_INSTANCE_CONFLICT/DICOM_SERIES_CONFLICT
  422 DICOM_INVALID · 413 · 400 · 401/403 · 503
```

| Critério | Upload direto (escolhido) | intent → presigned → complete |
| --- | --- | --- |
| Simplicidade | 1 requisição | 3 requisições + estado intermediário |
| Integridade | hash verificado pelo Gateway antes de gravar; depois write-once com checksum no S3 | exige verificação do objeto no `complete` |
| Idempotência | natural: SOP + SHA-256 (replay → 200) | idem, mais estado de intenção |
| Segurança | só o Gateway fala com o S3; o connector nunca vê credencial/URL de storage | URL assinada circula na clínica |
| Arquivos grandes | limitado por `MAX_DICOM_UPLOAD_BYTES` (1 GiB) e pelo tráfego passando no Gateway | melhor (direto ao S3, multipart) |

A evolução para presigned/multipart (estudos muito grandes) reaproveita o
`create_upload_target` write-once do `S3StorageProvider` e a intenção `pending` da 04C.

Classificação da resposta pelo worker: `SYNCED` (201/200); **quarentena** (409 de conflito,
422, 413 — os mesmos bytes nunca serão aceitos); **retry** (sem conexão, timeout, 5xx, 429,
400, 401/403 — credencial pode ser corrigida sem perder o exame).

## 7. Autenticação e TLS

- Token `oc_live_…` da credencial existente (Admin API ou `create-dev-connector`), scopes
  `connector:identify` + `ingestion:create` (o legado `ingest` inclui ambos).
- Origem: `CONNECTOR_TOKEN_FILE` (secret montado, relido a cada uso → rotação sem restart) ou
  `CONNECTOR_TOKEN`. Nunca gravado no SQLite, nunca logado (teste `test_logs_never_contain_token_or_phi`),
  `SecretStr` na configuração.
- HTTPS obrigatório em staging/produção (validação na inicialização). Não existe opção para
  desligar a verificação de certificado; CA privada via `CONNECTOR_GATEWAY_CA_BUNDLE`.

## 8. Observabilidade

Logs JSON (stdout) com `service, environment, connector_id, organization_id, event` e campos
técnicos (`item_id`, UIDs, SHA-256 parcial, `state`, `attempt`, `error_code`,
`calling_ae_title`). Os loggers do pynetdicom e do pydicom são isolados (em DEBUG eles
imprimiriam mensagens DIMSE e valores de elementos). A correlação ponta a ponta usa o id do
item como `X-Correlation-ID`: o mesmo valor aparece no `processing_jobs.correlation_id` e nos
eventos do Gateway.

Métricas em `/health/ready`: `spool_bytes`, `spool_item_count`, `unsynced_bytes`,
`oldest_unsynced_age_seconds`, `free_disk_bytes`, `items_by_state`.
