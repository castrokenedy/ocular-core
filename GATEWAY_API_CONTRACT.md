# OCULAR GATEWAY — API CONTRACT (v1)

> **Contrato de referência.** Este documento é a autoridade sobre o contrato HTTP do
> Ocular Gateway. A implementação atual é um **adapter temporário em Readdy Backend
> Functions**; o serviço definitivo será um **Ocular Gateway Python/FastAPI externo**
> que **deverá reproduzir exatamente este contrato** para permitir a migração sem
> alterar o frontend nem os conectores.

- **Versão da API:** `v1` · **revisão do contrato: v1.1** (Sprint 04B — Gateway Python é a implementação de referência; o adapter TS é legado. Mudanças em `gateway/docs/API_COMPATIBILITY.md`)
- **Serviço (contrato):** Ocular Gateway
- **Rede:** todas as rotas são servidas sob o prefixo `/api/v1/` (health fora do prefixo).
- **Transporte:** HTTPS, JSON (`application/json`).
- **Autoridade:** toda autenticação machine-to-machine é resolvida **no backend**.

---

## 1. Autenticação (Connector Authentication)

Os endpoints de connector exigem um **Connector Token** no header:

```
Authorization: Bearer <connector-token>
```

- O token é `oc_live_<random>` (32 bytes de entropia criptográfica).
- O servidor **nunca** armazena o token em texto puro — apenas `token_hash` (SHA-256) e um `token_prefix` para exibição.
- A resolução de `connector_id` e `organization_id` é feita **server-side a partir do token**.
- Um token revogado/expirado **deixa de ser aceito imediatamente**.

Códigos de falha de autenticação: `CONNECTOR_UNAUTHORIZED` (401), `CONNECTOR_REVOKED` (403), `CONNECTOR_CREDENTIAL_EXPIRED` (401), `CONNECTOR_DISABLED` (403), `INSUFFICIENT_SCOPE` (403).

**Expiração (v1.1):** a credencial pode ter `expires_at`. Expirada → `CONNECTOR_CREDENTIAL_EXPIRED` (401). `expires_at` nulo = não expira (credenciais existentes). Revogação tem precedência.

**Scopes (v1.1):** cada rota exige um scope; sem ele → `INSUFFICIENT_SCOPE` (403). Não há scope curinga.

| Scope | Rota |
| --- | --- |
| `connector:identify` | `GET /api/v1/connectors/me` |
| `connector:heartbeat` | `POST /api/v1/connectors/heartbeat` |
| `ingestion:create` | `POST /api/v1/ingestion/sessions` |
| `ingestion:read` | `GET /api/v1/ingestion/sessions/{id}` |
| `ingestion:complete` | `POST /api/v1/ingestion/sessions/{id}/complete` |

Credenciais legadas com `scope = "ingest"` equivalem aos cinco scopes acima durante a migração (configurável).

---

## 2. Health checks

### `GET /health/live`
Processo vivo (não verifica dependências).
```json
{ "status": "ok" }
```

### `GET /health/ready`
Verifica dependências necessárias para receber tráfego (configuração + conectividade de banco).
```json
{ "status": "ready", "checks": { "database": "ok" } }
```
Se o banco estiver indisponível → HTTP `503` com `{ "status": "not_ready", "checks": { "database": "unavailable" } }`.

---

## 3. Identidade do connector

### `GET /api/v1/connectors/me`
Valida o token e retorna o contexto resolvido server-side (útil como "quem sou eu").
```json
{
  "connectorId": "uuid",
  "organizationId": "uuid",
  "connectorName": "Connector Recepção — Unidade Sul",
  "scope": "ingest",
  "status": "authenticated",
  "scopes": ["connector:heartbeat", "connector:identify", "ingestion:complete", "ingestion:create", "ingestion:read"]
}
```

---

## 4. Heartbeat

### `POST /api/v1/connectors/heartbeat`
**Request**
```json
{
  "version": "0.1.0",
  "queueDepth": 3,
  "diskUsagePercent": 42.5,
  "status": "online",
  "devicesDetected": 2
}
```
**Server-side:** identifica o connector pelo token, atualiza `last_seen_at`, `version`,
`queue_depth`, `disk_usage`, `devices_detected`. O **status efetivo é derivado do
`last_seen_at`** (heartbeat recente → `online`; atrasado → `degraded`; expirado → `offline`) —
não se confia apenas no status enviado.

**Response 200**
```json
{ "accepted": true, "serverTime": "2026-09-29T12:00:00.000Z", "connectorId": "uuid", "status": "online" }
```

---

## 5. Ingestão — criação de sessão

### `POST /api/v1/ingestion/sessions`
**Headers**
```
Authorization: Bearer <connector-token>
Idempotency-Key: <string única>
Content-Type: application/json
```
**Request**
```json
{
  "studyInstanceUID": "1.2.826.0.1.3680043.8.498.0000000001",
  "expectedInstances": 128,
  "source": "dicom",
  "metadata": {}
}
```
- `organizationId` **não** é aceito como autoridade. Se vier no payload e divergir do token → rejeitado (cross-tenant).
- `source` ∈ `manual | upload | dicom | dicomweb | connector | api`.

**Idempotência (obrigatória):** requer o header `Idempotency-Key`. A combinação
`organization_id + idempotency_key` é única no banco (`ingestion_sessions_idem_uniq`).
Repetir a mesma chave **retorna a MESMA sessão** e não cria duplicata.

- **201 Created** quando a sessão é criada.
- **200 OK** quando uma sessão idempotente existente é retornada.

```json
{ "session": { "id": "uuid", "status": "created", "idempotency_key": "...", "...": "..." },
  "duplicated": true }
```

---

## 6. Ingestão — consulta e conclusão

### `GET /api/v1/ingestion/sessions/{id}`
Retorna a sessão **se pertencer à organização do token**; caso contrário `SESSION_NOT_FOUND` (404).
```json
{ "session": { "id": "uuid", "status": "receiving", "received_instances": 12 } }
```

### `POST /api/v1/ingestion/sessions/{id}/complete`
Valida a transição de estado, marca a sessão como `processing` e **enfileira um
processing_job** (`dicom_validation`) — **ACK rápido, processamento assíncrono**.
Não executa trabalho pesado (pydicom, thumbnail, IA) dentro da request.

**Response 202**
```json
{ "accepted": true, "sessionId": "uuid", "status": "processing", "processingJobId": "uuid", "duplicated": false }
```

**Idempotência (v1.1):** `complete` é idempotente. Se a conclusão já foi feita (a sessão já tem o
seu job `dicom_validation`), a resposta é **202** com o **mesmo** `processingJobId`, o `status`
atual da sessão e `"duplicated": true` — sem criar outro job, inclusive sob requests concorrentes.
Estados inválidos sem conclusão prévia (ex.: `completed`, `expired`) continuam `409`.

**Máquina de estados da ingestão (transições válidas):**
```
created → receiving → validating → matching → processing → ready → completed
   ↘          ↘            ↘           ↘           ↘
  error ← ─────────────── (qualquer estado não-terminal)
unmatched, expired
```
Estado terminal: `completed`, `expired`. Transição inválida → HTTP `409`. `created → processing` é válida (sessão totalmente recebida). Tabela completa: `gateway/app/domain/ingestion/state_machine.py`.

---

## 6b. Upload de instância DICOM (Sprint 04D — OCULAR Connector)

### `POST /api/v1/ingestion/dicom-instances`

Scope `ingestion:create` (o mesmo da criação de sessão — enviar uma instância é criar dados de ingestão; nenhum scope novo). Um arquivo DICOM Part 10 por requisição, corpo binário.

| Header | Obrigatório | Descrição |
| --- | --- | --- |
| `Authorization: Bearer <token>` | sim | organização e connector vêm só da credencial |
| `Content-Type: application/dicom` | sim | |
| `X-Content-SHA256` | sim | SHA-256 hex do corpo; divergência → 400 antes de persistir |
| `X-Correlation-ID` | não | o Connector envia o id do item do spool |

Resposta (sem PHI): `status` (`stored`/`duplicate`), `duplicated`, `organizationId`, `studyId`,
`seriesId`, `instanceId`, `studyInstanceUID`, `seriesInstanceUID`, `sopInstanceUID`, `sha256`,
`sizeBytes`, `processingJobId`.

| HTTP | Código | Quando |
| --- | --- | --- |
| 201 | — | armazenado (original write-once no S3 + Study/Series/Instance) |
| 200 | — | mesmo `SOPInstanceUID` + mesmo SHA-256 já armazenado (idempotente) |
| 400 | `INVALID_REQUEST` | Content-Type, checksum ausente/inválido/divergente, corpo vazio |
| 409 | `DICOM_INSTANCE_CONFLICT` / `DICOM_SERIES_CONFLICT` | mesmo SOP com outros bytes / série de outro estudo |
| 413 | `PAYLOAD_TOO_LARGE` | acima de `MAX_DICOM_UPLOAD_BYTES` (1 GiB) |
| 422 | `DICOM_INVALID` | não é DICOM ingerível |
| 503 | `STORAGE_UNAVAILABLE` / `DATABASE_UNAVAILABLE` | transitório; reenviar é seguro |

---

## 7. Correlation ID e Request ID

- **Request ID:** identifica uma única request HTTP. Gerado no Gateway se `X-Request-ID` não vier.
- **Correlation ID:** identifica uma operação distribuída (logs, eventos, jobs, IA, RetiSync). Se o cliente enviar `X-Correlation-ID`, é preservado; caso contrário o Gateway gera (igual ao request id).
- Ambos são devolvidos no **error model** e propagados para `event_log.correlation_id`, `processing_jobs.metadata` e logs estruturados.

---

## 8. Error model (padronizado)

```json
{
  "error": {
    "code": "CONNECTOR_UNAUTHORIZED",
    "message": "Connector authentication failed.",
    "requestId": "uuid",
    "correlationId": "uuid"
  }
}
```

| Código | HTTP | Significado |
| --- | --- | --- |
| `CONNECTOR_UNAUTHORIZED` | 401 | Token ausente/inválido |
| `CONNECTOR_REVOKED` | 403 | Credencial revogada |
| `CONNECTOR_DISABLED` | 403 | Connector desativado/inexistente |
| `INVALID_REQUEST` | 400 / 403 / 409 | Payload/rota/transição inválidos; cross-tenant (403) |
| `CONNECTOR_CREDENTIAL_EXPIRED` | 401 | Credencial expirada (v1.1) |
| `INSUFFICIENT_SCOPE` | 403 | Credencial sem o scope da rota (v1.1) |
| `IDEMPOTENCY_CONFLICT` | 409 | Mesma `Idempotency-Key` com payload diferente |
| `PAYLOAD_TOO_LARGE` | 413 | Corpo acima do limite (256 KiB) (v1.1) |
| `SESSION_NOT_FOUND` | 404 | Sessão inexistente ou de outra organização |
| `DATABASE_UNAVAILABLE` | 503 | Dependência indisponível |
| `INTERNAL_ERROR` | 500 | Erro inesperado (nunca expõe stack trace) |

`UNAUTHENTICATED` (401), `FORBIDDEN` (403) e `NOT_FOUND` (404) são usados pela
**Admin API** (user JWT). Recurso de outra organização → `NOT_FOUND`.

---

## 9. Admin API (user JWT) — superfície administrativa

Usada pelo frontend administrativo (não é M2M). Autentica com o JWT do usuário e resolve
a organização **server-side** via `org_members`. Corpo sempre com `op`:

| `op` | Efeito |
| --- | --- |
| `connectors.register` | Cria connector + emite credencial (token retornado **uma única vez**) |
| `connectors.revoke` | Revoga o connector e todas as credenciais ativas |
| `credentials.issue` | Emite nova credencial (rotação) para um connector |
| `credentials.revoke` | Revoga uma credencial individual (efeito imediato) |

O frontend **nunca** gera token, **nunca** hasheia token e **nunca** valida credencial — apenas administra.

**v1.1 — Admin API REST (Gateway Python):** `GET/POST /api/v1/admin/connectors`,
`POST /api/v1/admin/connectors/{id}/disable|enable|revoke`,
`GET/POST /api/v1/admin/connectors/{id}/credentials`, `POST /api/v1/admin/credentials/{id}/revoke`.
A organização vem de `org_members` (sem organização padrão de fallback); com várias memberships,
`X-Organization-ID` escolhe uma das do usuário. O token é devolvido uma única vez e nunca
persistido. O endpoint `op` acima é do adapter legado.

---

## 10. Compatibilidade de migração

O Ocular Gateway Python deve expor os mesmos caminhos, verbos, headers, payloads e códigos
de erro. Quando isso acontecer, a única mudança necessária no produto será apontar o
`GATEWAY_CONNECTOR_BASE` (e o endpoint admin) para o novo host — **sem tocar no domínio**.