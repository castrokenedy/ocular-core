# OCULAR Gateway v0.2 — Arquitetura

## 1. Papel

Fronteira M2M entre os connectors das clínicas e o Ocular Cloud. Autentica máquinas (com
scopes), resolve o tenant server-side, registra sessões de ingestão de forma idempotente e
enfileira processamento assíncrono. Administra connectors e credenciais (Admin API, JWT do
provedor de identidade existente). Tem uma **fundação DICOM** (leitura read-only, checksum,
validação, metadata, Study/Series/Instance) ainda não ligada a rotas — ver
[DICOM_PIPELINE.md](DICOM_PIPELINE.md).

```
Connector ──HTTPS──▶ ALB ──▶ Gateway (N tasks stateless) ──▶ OCULAR PostgreSQL (Local Lab → RDS/Aurora)
Admin UI  ──HTTPS──▶  │            │  role ocular_gateway      ├─ ingestion_sessions
                      │            │  + RLS por transação      ├─ processing_jobs  ◀── workers (futuro)
                      │            │                           └─ event_log (outbox) ──▶ EventBridge (futuro)
                      │            └─▶ ObjectStorageProvider ──▶ S3 (futuro)
```

### 1.1 Plataforma de dados (decisão arquitetural)

| Componente | Papel | Desenvolvimento | Produção (alvo) |
| --- | --- | --- | --- |
| **OCULAR PostgreSQL** | **system of record clínico** (Clinical Core: pacientes, estudos, instâncias, derivatives, jobs, eventos, auditoria) | PostgreSQL do Local Lab | PostgreSQL gerenciado na AWS (RDS/Aurora ou equivalente) |
| Object storage | originais DICOM (imutáveis) e derivatives | MinIO | S3 |
| Supabase / Readdy | **dependência transicional** do frontend e da identidade (login/JWT) | projeto Readdy | a ser substituída; **não** é o banco alvo do Clinical Core |

- O frontend depende da **OCULAR API** (Gateway/Viewer API), não do banco clínico diretamente.
- Nenhuma nova dependência clínica permanente no Supabase. As migrations do Gateway (em
  especial `0007`) visam o OCULAR PostgreSQL; nenhuma é executada contra o Supabase/Readdy.
- Qualquer banco existente só recebe migrations depois do schema audit
  (`scripts/audit_schema.py`).

## 2. Camadas

| Camada | Pacote | Responsabilidade | Pode importar |
| --- | --- | --- | --- |
| HTTP | `app/api` | rotas, dependências (auth, scopes, admin, sessão de banco), middleware, error model | services, schemas, core |
| Schemas | `app/schemas` | payloads (Pydantic v2) | domain |
| Services | `app/services` | casos de uso e **fronteira transacional** (commit) | domain, repositories, events |
| Domain | `app/domain` | regras puras: state machine, fingerprint, status efetivo, scopes, erros tipados, Study/Series/Instance, matching de paciente | nada de infra (imaging/patients consomem o DTO `DicomMetadata`, sem tipos do pydicom) |
| DICOM | `app/dicom` | leitura read-only (pydicom), checksum, metadata com PHI isolada, validação | — |
| Repositories | `app/repositories` | SQL; **toda consulta de tenant recebe `organization_id`** | models |
| Models | `app/models` | mapeamento SQLAlchemy 2 do schema existente | — |
| Events | `app/events` | `EventPublisher` (protocolo) + `DatabaseEventPublisher` | models |
| Storage | `app/storage` | `ObjectStorageProvider` (protocolo) + provider local de dev | — |
| Core | `app/core` | config, logging JSON, contexto de request, **contexto de tenant no banco** (`db_context`), verificação de JWT admin, tokens, engine | — |

Nenhum SDK AWS/Supabase no domínio. Monólito modular, sem microsserviços.

## 3. Ciclo de uma request

1. `RequestContextMiddleware` (ASGI puro): `request_id`/`correlation_id`, limite de corpo (413
   `PAYLOAD_TOO_LARGE`), contextvars, headers de resposta, access log, barreira final de erro.
2. `get_db_session`: uma `AsyncSession` por request; em erro faz rollback (libera row locks).
3. Connector: `Bearer` → checagem sintática → `sha256` → `app.token_hash` na transação → lookup
   da credencial → revogada? expirada? → `app.organization_id` → connector (revogado/desabilitado?)
   → `ConnectorContext(connector_id, organization_id, scopes, …)` → `last_used_at`.
   `require_scope(Scope.X)` recusa com 403 `INSUFFICIENT_SCOPE` quem não tem o scope da rota.
4. Admin: `AdminTokenVerifier` verifica o JWT (assinatura, `exp`, `iss`, `aud`, `sub` UUID) →
   `org_members` resolve organização e role → `app.user_id`/`app.organization_id`.
5. O service executa o caso de uso e faz `commit`. O listener `after_begin` reaplica o contexto
   de tenant (`SET LOCAL`) em cada transação da request.
6. Exceções tipadas (`app/domain/errors.py`) viram o envelope do contrato; falha de conexão com o
   banco vira 503 `DATABASE_UNAVAILABLE`.

## 4. Idempotência da criação de sessão

- Unicidade garantida pelo **banco**: `ingestion_sessions_idem_uniq (organization_id, idempotency_key)`.
- `INSERT … ON CONFLICT DO NOTHING RETURNING *`: a segunda request concorrente espera a primeira;
  após o commit, não recebe linha e lê a sessão vencedora. Se a primeira fizer rollback, a segunda
  insere — **o exame não se perde**. Não há SELECT-antes-do-INSERT.
- **Fingerprint** (`request_fingerprint`): SHA-256 do JSON canônico do payload normalizado +
  `connector_id`. Mesmo fingerprint → 200 `duplicated`; diferente → 409 `IDEMPOTENCY_CONFLICT`;
  sessão legada sem fingerprint → 200.
- Provas: `test_idempotency_race.py` (determinística) e `test_concurrency.py` (20 paralelas → 1 linha).

## 5. Máquina de estados

`app/domain/ingestion/state_machine.py` é a única fonte das transições (`can_transition`,
`ensure_transition`). Transição inválida → 409 `INVALID_REQUEST`.

```
created    → receiving | validating | matching | processing | error | expired
receiving  → validating | matching | processing | error | expired
validating → matching | processing | error | expired
matching   → processing | unmatched | error | expired
processing → ready | completed | unmatched | error
ready      → completed | error
unmatched  → processing | completed | error
error      → processing | expired
completed, expired → (terminais)
```

`created → processing` é válido por decisão aprovada (sessão totalmente recebida).

## 6. Complete idempotente (ACK rápido)

`complete` é uma declaração única do connector ("upload terminado"); seu efeito é "a sessão tem
um job `dicom_validation`". Uma transação com `SELECT … FOR UPDATE` na sessão (filtrada por
organização):

1. job de conclusão já existe → **replay**: 202, mesmo `processingJobId`, status atual,
   `duplicated: true`; nada é escrito;
2. sem job e `status = processing` (inconsistência legada do adapter) → cria o job que faltava;
3. sem job → `ensure_transition(status, processing)` (409 se inválido) → `status = processing` →
   job (`queued`, attempts 0, max_attempts 5, priority 0, `correlation_id`) → eventos → auditoria.

N `complete` concorrentes serializam no lock: o primeiro cria o job, os outros fazem replay
(`test_concurrent_completes_create_exactly_one_job`: 20 requests → 1 job, 1 mudança de estado).
A busca usa `ix_processing_jobs_entity` (migration 0003). Reprocessar uma sessão com erro **não**
é `complete`; será uma operação separada.

## 7. Eventos, auditoria e telemetria

`DomainEvent` → `EventPublisher.publish()`. `DatabaseEventPublisher` grava em `event_log` **na
mesma transação** da mudança de estado (transactional outbox). Evolução: um relay publica no
EventBridge sem mudar o domínio.

| Tipo | Destino | Exemplos |
| --- | --- | --- |
| **Telemetria operacional** | snapshot em `connectors` (`last_seen_at`, versão, fila, disco, equipamentos) + log JSON | cada heartbeat |
| **Evento de domínio** (`event_log`, append-only) | mudanças relevantes | `connector.online` (primeiro contato ou retorno após `CONNECTOR_RECONNECT_EVENT_AFTER_SECONDS`), `connector.version_changed`, `connector.registered/enabled/disabled/revoked`, `connector.credential.issued/revoked`, `ingestion.session.created/duplicate/status_changed`, `processing.job.created` |
| **Auditoria** (`audit_logs`) | operações críticas, com `user_id` quando há humano | `connector.registered/enabled/disabled/revoked`, `connector.credential.issued/revoked`, `ingestion.session.created`, `ingestion.session.completed` |

O Gateway não tem caminho de falha de ingestão hoje (quem falha é o processamento): o worker
futuro deve registrar `ingestion.session.failed` como evento **e** auditoria ao levar a sessão a
`error`. Retenção/particionamento de `event_log`: pendente.

## 8. Storage

> Sprint 04C: `S3StorageProvider` (MinIO/AWS S3) e a persistência do Imaging Core foram
> implementados — `app/storage/s3.py`, `app/services/dicom_ingestion.py`. Chave dos originais de
> imagem: `imaging_original_key()` →
> `organizations/{org}/studies/{study}/series/{series}/instances/{instance}/original.dcm`.
> Consistência DB ↔ storage (`pending → stored`): [STORAGE_CONSISTENCY.md](STORAGE_CONSISTENCY.md).
> A chave por sessão abaixo continua reservada ao futuro upload do connector.

`ObjectStorageProvider`: `put_object` (write-once, SHA-256 verificado), `create_upload_target`,
`create_download_target`, `exists`, `head`, `read_sha256`, `delete`. Originais DICOM:
`original_object_key(org, session, object)` →
`organizations/{org}/ingestion/{session}/originals/{uuid}.dcm` — só UUIDs tipados; sem nome de
paciente, CPF ou nome de arquivo. `LocalFilesystemStorageProvider` é só para dev/testes (recusa
staging/produção). Nenhuma rota usa storage ainda. Próximo: `S3StorageProvider` (URL
pré-assinada, `If-None-Match: *`, `x-amz-checksum-sha256`, SSE-KMS, Object Lock opcional).

## 9. Schema e migrations

| Revisão | Conteúdo | Banco existente | Banco novo |
| --- | --- | --- | --- |
| `0001_baseline` | tabelas do pipeline (`IF NOT EXISTS`); downgrade proibido | **`stamp`**, não executar | `upgrade head` |
| `0002_gateway_columns` | `request_fingerprint`, `processing_jobs.correlation_id` | `upgrade` | idem |
| `0003_credential_expiry_and_admin` | `expires_at`, `org_members` (`IF NOT EXISTS`), índice CONCURRENTLY | `upgrade` | idem |
| `0004_gateway_role_and_rls` | role `ocular_gateway`, grants mínimos, policies RLS | `upgrade` após revisar policies existentes | idem |
| `0005_imaging_core` | `imaging_studies/series/instances` (`IF NOT EXISTS`), colunas `sha256`/`storage_*`, unicidade por UID e organização, grants (sem DELETE) + RLS | `upgrade` após auditar duplicatas de `SeriesInstanceUID` | idem |
| `0006_imaging_processing` | lease/retry em `processing_jobs`, `processing_*` em `imaging_instances`, `imaging_derivatives`, `imaging_workers`, role `ocular_worker` + RLS | `upgrade` | idem |
| `0007_patient_association` | `patients` do Clinical Core (`IF NOT EXISTS`, sem tabela paralela), índice `ix_patients_org_mrn`, leitura por coluna (sem nome/contato) + RLS para `ocular_gateway`, `UPDATE (patient_id, match_result)` em `imaging_studies` | só OCULAR PostgreSQL, após schema audit (tabela `patients` existente é reutilizada; exige `id, organization_id, medical_record_number, dob, sex`). **Nunca no Supabase/Readdy** | `upgrade head` |
| `0008_patient_summary_name` | `GRANT SELECT (name) ON patients` ao `ocular_gateway` (summary do Imaging Workspace); e-mail/telefone/notas/status continuam sem grant | só OCULAR PostgreSQL. **Nunca no Supabase/Readdy** | `upgrade head` |

Banco existente: audit → reconcile (migrations novas) → `stamp 0001_baseline` → `upgrade head` →
audit. Estado da auditoria do Supabase: [DATABASE_SCHEMA_AUDIT.md](DATABASE_SCHEMA_AUDIT.md).
Roles, grants e RLS: [DATABASE_SECURITY.md](DATABASE_SECURITY.md). Tabela de versão:
`gateway_alembic_version`.

## 10. Operação (AWS-ready)

- **Stateless**; `/health/live` (processo) para ECS, `/health/ready` (PostgreSQL) para o ALB.
- **Graceful shutdown**: SIGTERM → drena até `GRACEFUL_SHUTDOWN_SECONDS` (25 s < `stopTimeout`
  30 s) → `engine.dispose()`.
- `timeout_keep_alive=65` (> idle timeout do ALB). Timeouts explícitos de conexão, pool,
  `statement_timeout`, readiness e JWKS.
- Pooler em modo transação: `DB_DISABLE_PREPARED_STATEMENTS=true` (compatível com o `SET LOCAL`).
- Logs JSON no stdout; logger do pydicom isolado (PHI). OpenTelemetry opt-in, **não testado com
  collector**. Sem `/metrics`.
- `pydicom` é dependência principal; pynetdicom, NumPy, OpenCV e scikit-image seguem no extra
  `imaging`, **não** instalados na imagem.

## 11. Imaging worker e Viewer API (Sprint 04E-A)

Um segundo processo, com o mesmo código e a mesma imagem (`python -m app.worker`), consome os
jobs de processamento por claim com lease no PostgreSQL e grava derivatives versionados no
object storage. O processo HTTP não faz processamento de pixels. A Viewer API
(`/api/v1/imaging/*`, JWT de usuário + membership) lê o modelo e emite URLs assinadas
temporárias. Ver [IMAGING_PROCESSING_ARCHITECTURE.md](IMAGING_PROCESSING_ARCHITECTURE.md) e
[VIEWER_API_CONTRACT.md](VIEWER_API_CONTRACT.md).

## 12. Associação de pacientes (Sprint 04E)

- **Link manual** explícito e auditado: `StudyPatientLinkService` é a única autoridade
  (CLI hoje; Admin API e fila de reconciliação no futuro). Detalhes:
  [LOCAL_VIEWER_E2E.md §5](LOCAL_VIEWER_E2E.md).
- **Matching automático** é *opt-in*: `PATIENT_MATCHING_ENABLED=false` por padrão (fail-safe
  durante a validação com equipamentos reais). Ligado, ele só associa por identificador único
  exato (`PatientID` = `medical_record_number`, mesma organização, sem contradição
  demográfica). Ambíguo → `CONFLICT`; nada → `UNMATCHED`.
- **Decisão futura (não implementada):** a flag global deve evoluir para uma política por
  organização, equipamento ou integração, com modos como `MANUAL_ONLY`, `EXACT_PATIENT_ID` e
  `EXACT_PATIENT_ID_WITH_DEMOGRAPHICS`.
