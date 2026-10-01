# OCULAR Gateway — Compatibilidade de API (contrato v1.1)

A partir da Sprint 04B **o Gateway Python é a implementação de referência** do backend. O
contrato [`../../GATEWAY_API_CONTRACT.md`](../../GATEWAY_API_CONTRACT.md) foi atualizado para
v1.1. O adapter TypeScript (`supabase/functions/*`) passa a ser legado: comportamentos dele que
eram bugs ou limitações **não** são reproduzidos; o que o adapter e o frontend precisam mudar está
na §5.

## 1. Estado por endpoint

| Endpoint | Scope exigido | Estado | Testes |
| --- | --- | --- | --- |
| `GET /health/live` | — | IMPLEMENTED · TESTED | `test_health.py` |
| `GET /health/ready` | — | IMPLEMENTED · TESTED | `test_health.py` |
| `GET /api/v1/connectors/me` | `connector:identify` | IMPLEMENTED · TESTED | `test_auth.py`, `test_scopes_and_expiry.py` |
| `POST /api/v1/connectors/heartbeat` | `connector:heartbeat` | IMPLEMENTED · TESTED | `test_heartbeat.py` |
| `POST /api/v1/ingestion/sessions` | `ingestion:create` | IMPLEMENTED · TESTED | `test_ingestion.py`, `test_concurrency.py`, `test_idempotency_race.py` |
| `GET /api/v1/ingestion/sessions/{id}` | `ingestion:read` | IMPLEMENTED · TESTED | `test_ingestion.py` |
| `POST /api/v1/ingestion/sessions/{id}/complete` | `ingestion:complete` | IMPLEMENTED · TESTED (idempotente) | `test_ingestion.py`, `test_complete_idempotency.py`, `test_concurrency.py` |
| `POST /api/v1/ingestion/dicom-instances` | `ingestion:create` | IMPLEMENTED · TESTED (Sprint 04D; usado pelo OCULAR Connector) | `test_dicom_upload_api.py`, `connector/tests/test_offline_e2e.py` |
| `GET /api/v1/admin/imaging/studies/{id}` | JWT admin | IMPLEMENTED · TESTED (Sprint 04C) | `test_imaging_api.py` |
| `GET /api/v1/admin/connectors` | JWT admin | IMPLEMENTED · TESTED | `test_admin_api.py` |
| `POST /api/v1/admin/connectors` | JWT admin | IMPLEMENTED · TESTED | `test_admin_api.py` |
| `POST /api/v1/admin/connectors/{id}/disable` · `/enable` | JWT admin | IMPLEMENTED · TESTED | `test_admin_api.py` |
| `POST /api/v1/admin/connectors/{id}/revoke` | JWT admin | IMPLEMENTED · TESTED | `test_admin_api.py` |
| `GET /api/v1/admin/connectors/{id}/credentials` | JWT admin | IMPLEMENTED · TESTED | `test_admin_api.py` |
| `POST /api/v1/admin/connectors/{id}/credentials` | JWT admin | IMPLEMENTED · TESTED | `test_admin_api.py` |
| `POST /api/v1/admin/credentials/{id}/revoke` | JWT admin | IMPLEMENTED · TESTED | `test_admin_api.py` |
| Admin API com JWT **real do Supabase (JWKS)** | — | IMPLEMENTED · **não testado contra o Supabase** (testado com chaves geradas no teste) | — |

## 2. Mudanças da v1.1 (decisões aprovadas)

| # | Mudança | Antes (v1 / adapter) | Agora |
| --- | --- | --- | --- |
| C1 | **`complete` idempotente** | segundo `complete` → 409 | O efeito de `complete` é "a sessão tem **um** job `dicom_validation`". Se o job já existe, a resposta é **202** com o **mesmo** `processingJobId`, o `status` **atual** da sessão e `"duplicated": true` — sem novo job nem novos eventos, mesmo que o worker já tenha levado a sessão a `ready`/`completed`/`error`/`unmatched`. Sob concorrência, N requests → 1 mudança efetiva, 1 job (lock `FOR UPDATE`). Estados realmente inválidos **sem** job (`completed`, `expired`, `ready`) continuam 409. Sessão legada em `processing` **sem** job (bug do adapter) recebe o job que faltava. |
| C2 | **`created → processing`** | ambíguo no diagrama | Transição válida (uma sessão totalmente recebida pode ir direto para processamento). Tabela completa em `app/domain/ingestion/state_machine.py`. |
| C3 | **`PAYLOAD_TOO_LARGE` (413)** | `INVALID_REQUEST`/413 | Código próprio `PAYLOAD_TOO_LARGE`, HTTP 413, corpo > `MAX_JSON_BODY_BYTES` (256 KiB). |
| C4 | **Scopes de máquina** | nenhum (`scope` era só informativo) | Cada rota exige seu scope → senão **403 `INSUFFICIENT_SCOPE`**. Credencial sem scope válido não acessa nada. Sem wildcard. |
| C5 | **Expiração de credencial** | não existia | `connector_credentials.expires_at` (nullable). Expirada → **401 `CONNECTOR_CREDENTIAL_EXPIRED`**. `NULL` = não expira (todas as credenciais existentes). Revogação tem precedência sobre expiração. |
| C6 | **Admin API REST** | um único `POST` com `op` (`gateway-admin`) | Rotas REST sob `/api/v1/admin` (§1). `UNAUTHENTICATED` 401 · `FORBIDDEN` 403 · `NOT_FOUND` 404 (recurso de outra organização). |
| C7 | **Política de eventos** | 1 `connector.heartbeat` em `event_log` por heartbeat | Heartbeat é **telemetria**: atualiza o snapshot do connector e o log estruturado. `event_log` recebe só `connector.online` (primeiro contato ou volta após `CONNECTOR_RECONNECT_EVENT_AFTER_SECONDS`) e `connector.version_changed`. |
| C8 | `/connectors/me` | `{…, scope}` | + `scopes` (lista efetiva). Aditivo. |
| C9 | resposta do `complete` | `{accepted, sessionId, status, processingJobId}` | + `duplicated`. Aditivo. |

### Scopes

| Scope | Rota |
| --- | --- |
| `connector:identify` | `GET /api/v1/connectors/me` |
| `connector:heartbeat` | `POST /api/v1/connectors/heartbeat` |
| `ingestion:create` | `POST /api/v1/ingestion/sessions` |
| `ingestion:read` | `GET /api/v1/ingestion/sessions/{id}` |
| `ingestion:complete` | `POST /api/v1/ingestion/sessions/{id}/complete` |

Armazenamento: a coluna texto `connector_credentials.scope` guarda os scopes separados por espaço
(estilo OAuth). Credenciais emitidas pela Admin API Python recebem os 5 por padrão ou um subconjunto
pedido. **Compatibilidade:** o valor legado `ingest` (credenciais do adapter TS) é expandido para os
5 scopes explícitos enquanto `LEGACY_INGEST_SCOPE_ENABLED=true` (padrão). Depois de reemitir todas
as credenciais, desligar a flag faz `ingest` não valer nada.

### Ordem das verificações de autenticação

`401 CONNECTOR_UNAUTHORIZED` (sintaxe/hash desconhecido) → `403 CONNECTOR_REVOKED` → `401
CONNECTOR_CREDENTIAL_EXPIRED` → `403 CONNECTOR_DISABLED`/`CONNECTOR_REVOKED` (connector) →
`403 INSUFFICIENT_SCOPE` (por rota).

### Admin API: mapeamento das operações do adapter

| `op` do `gateway-admin` | Rota Python |
| --- | --- |
| `connectors.register` | `POST /api/v1/admin/connectors` → `{connector, credential, token}` (201) |
| `connectors.revoke` | `POST /api/v1/admin/connectors/{id}/revoke` |
| `credentials.issue` | `POST /api/v1/admin/connectors/{id}/credentials` → `{credential, token}` (201) |
| `credentials.revoke` | `POST /api/v1/admin/credentials/{id}/revoke` (idempotente) |
| — (novo) | `GET /connectors`, `GET /connectors/{id}/credentials`, `POST /connectors/{id}/disable` e `/enable` |

Linhas de connector e credencial mantêm o formato snake_case de `src/types/connector.ts`, **sem
`token_hash`**, mais `effective_status` e `scopes`. O token em texto puro só aparece na resposta de
criação (`Cache-Control: no-store`).

Organização do admin: resolvida por `org_members` (`user_id = sub` do JWT). Com uma membership, é
usada; com várias, `X-Organization-ID` escolhe uma **das suas** (senão 400); role precisa estar em
`ADMIN_ALLOWED_ROLES` (padrão `owner,admin`); sem membership → 403.

## 3. Divergências mantidas da v0.1 (Python como referência)

| # | Tema | Adapter TS | Gateway Python |
| --- | --- | --- | --- |
| D1 | `requestId` no erro | `""` na maioria dos handlers | sempre preenchido |
| D2 | Mesma `Idempotency-Key`, payload diferente | devolve a sessão antiga (200) | 409 `IDEMPOTENCY_CONFLICT` (sessões legadas sem fingerprint: 200) |
| D4 | Atomicidade do `complete` | podia responder 202 com `processingJobId: null` | uma transação; job sempre presente |
| D6 | Rota/método desconhecido | autentica antes, ecoa o path | 400 `INVALID_REQUEST` sem autenticar e sem ecoar |
| D7 | `{id}` malformado | provável 503 | 404 `SESSION_NOT_FOUND` |
| D8–D10 | Validação de payload | aceitava JSON inválido, tipos errados, qualquer `source`/UID | 400 `INVALID_REQUEST` |
| D11 | `metadata.source` vs `source` | `metadata.source` sobrescrevia | `source` do topo prevalece |
| D13 | Status `disabled` | inexistente | `CONNECTOR_DISABLED`; Admin API `disable`/`enable` |
| D14 | CORS | refletia qualquer origem | allowlist `CORS_ALLOW_ORIGINS` |
| D15 | Headers de resposta | — | `X-Request-ID`, `X-Correlation-ID`, `Cache-Control: no-store`, `nosniff` |
| D16 | `/health/ready` | `SELECT` em `organizations` | `SELECT 1` com timeout |
| D17 | Timestamps | `+00:00` | `Z` (ambos ISO 8601) |
| D18 | Status `duplicate` | existe no frontend | nunca gravado; linha legada `duplicate` não transiciona |
| D20 | **Admin sem membership** | **cai na organização padrão `DEFAULT_ORG_ID`** — qualquer usuário autenticado sem vínculo administraria essa org | **403 `FORBIDDEN`** |
| D21 | Admin com várias organizações | usa a membership mais antiga, silenciosamente | exige `X-Organization-ID` (validado contra as memberships) |

## 4. Códigos de erro (v1.1)

| Código | HTTP | Superfície |
| --- | --- | --- |
| `CONNECTOR_UNAUTHORIZED` | 401 | connector |
| `CONNECTOR_CREDENTIAL_EXPIRED` | 401 | connector (**novo**) |
| `CONNECTOR_REVOKED` | 403 | connector |
| `CONNECTOR_DISABLED` | 403 | connector |
| `INSUFFICIENT_SCOPE` | 403 | connector (**novo**) |
| `INVALID_REQUEST` | 400 / 403 (cross-tenant) / 409 (transição, estado do connector) | ambas |
| `IDEMPOTENCY_CONFLICT` | 409 | connector |
| `SESSION_NOT_FOUND` | 404 | connector |
| `PAYLOAD_TOO_LARGE` | 413 | ambas (**novo**) |
| `UNAUTHENTICATED` | 401 | admin |
| `FORBIDDEN` | 403 | admin |
| `NOT_FOUND` | 404 | admin |
| `DATABASE_UNAVAILABLE` | 503 | ambas |
| `INTERNAL_ERROR` | 500 | ambas |

## 5. O que o adapter TS e o frontend precisam mudar

Nada disso foi alterado nesta sprint (frontend fora do escopo). Lista para quem for migrar:

| Onde | Mudança necessária |
| --- | --- |
| `src/lib/gateway.ts` | `GATEWAY_CONNECTOR_BASE` fixo em Supabase Functions → ler de variável (ex.: `VITE_PUBLIC_GATEWAY_URL`). |
| `src/lib/gateway.ts` (`FRIENDLY`) | mensagens para `INSUFFICIENT_SCOPE`, `CONNECTOR_CREDENTIAL_EXPIRED`, `PAYLOAD_TOO_LARGE`. |
| Simulador (`SimulatorPanel`) | tratar `complete` repetido como sucesso (`duplicated: true`) em vez de erro. |
| `connectors.service.ts` | Admin API: trocar `POST {op}` pelas rotas REST (§2); enviar `X-Organization-ID` quando o usuário tiver várias organizações. |
| `src/types/connector.ts` | `ConnectorCredential.token_hash` não vem mais; novos campos `expires_at`, `scopes`, `effective_status`; `ConnectorStatus` ganha `disabled`; `IngestionStatus` ganha `expired`. |
| Aba Event Log | não haverá mais um `connector.heartbeat` por batida; usar `connector.online` / `connector.version_changed` e o snapshot do connector (`last_seen_at`, métricas). |
| `gateway-admin` (TS), se continuar em uso | parar o fallback para `DEFAULT_ORG_ID` (D20); emitir scopes explícitos em vez de `ingest`. |
| Deploy | `CORS_ALLOW_ORIGINS` com a origem do admin; `ADMIN_JWT_ISSUER`/`ADMIN_JWT_JWKS_URL` do projeto Supabase. |
