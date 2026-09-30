# OCULAR — SECURITY ARCHITECTURE

> Princípios: **authenticate machines server-side · never trust tenant ids from clients ·
> persist critical state · make ingestion idempotent · isolate failures · never lose a
> clinical exam.**

## 1. Connector Authentication (machine-to-machine)

- Conectores autenticam com `Authorization: Bearer <connector-token>`.
- O token (`oc_live_<random>`, 32 bytes de entropia) é validado **no backend**, nunca no browser.
- O servidor armazena apenas o **hash SHA-256** (`token_hash`) e um `token_prefix` para exibição.
- O token em texto puro é retornado **uma única vez** no registro/rotação.
- Busca por `token_hash` (índice) — não há comparação de segredo em texto puro.
- Credencial **revogada** (`status = revoked` ou `revoked_at` preenchido) → recusada imediatamente (`CONNECTOR_REVOKED`).
- Connector revogado → `CONNECTOR_DISABLED` / `CONNECTOR_REVOKED`.

## 2. Tenant Context (isolamento por organização)

- A organização é resolvida **server-side**: no connector API a partir da credencial; no admin API a partir do `org_members` do usuário.
- **`organization_id` enviado pelo cliente nunca é autoridade.** Se divergir do contexto autenticado → rejeitado (HTTP 403).
- Toda consulta de sessão filtra por `organization_id` do contexto — `SESSION_NOT_FOUND` se não pertencer à organização.
- Isolamento reforçado no banco por **RLS** (`is_org_member(organization_id)`) em todas as tabelas de imagem, pipeline e clínicas.

## 3. Token Lifecycle

| Fase | Comportamento |
| --- | --- |
| Emissão | Token gerado com `crypto.getRandomValues(32 bytes)`; hash salvo; plaintext exibido uma vez |
| Uso | `last_used_at` atualizado a cada request autenticada |
| Rotação | `credentials.issue` emite nova credencial sem derrubar a antiga |
| Revogação | `credentials.revoke` (individual) / `connectors.revoke` (todas as ativas) — efeito imediato |
| Expiração | Preparado (campo de status); política futura |

## 4. Request ID & Correlation ID

- **Request ID:** uma request HTTP. Gerado pelo Gateway se ausente (`X-Request-ID`).
- **Correlation ID:** uma operação distribuída. Preservado de `X-Correlation-ID` ou gerado igual ao request id.
- Propagados para logs, `event_log.correlation_id` e `processing_jobs.metadata` — base para rastreabilidade futura (AI, RetiSync, jobs).

## 5. Error Model

- Resposta padronizada `{ error: { code, message, requestId, correlationId } }`.
- **Nunca** expõe stack trace ou detalhe interno de banco em produção.
- Detalhes internos são logados **server-side** apenas.

## 6. Logs / Observabilidade

- Logs **estruturados em JSON** com `timestamp, level, service, environment, request_id, correlation_id, organization_id, connector_id, event`.
- **Nunca** registra: Bearer token, imagens, laudos, metadata clínica completa, CPF, segredos.
- `audit_logs` registra operações críticas (register/revoke/issue, ingestão), sem conteúdo clínico.
- `event_log` é append-only (pipeline de observabilidade).

## 7. Secrets

- Nenhum segredo hardcoded. `SERVICE_ROLE_KEY`, `SUPABASE_URL`, `SUPABASE_ANON_KEY` vêm do ambiente do backend (Edge Function secrets).
- A **Service Role Key nunca** vai ao frontend — só é usada dentro das Backend Functions.
- Credenciais de equipamentos (AE Title, IP, porta) nunca são expostas na interface.

## 8. Clientes Supabase (padrão obrigatório)

Quando uma función verifica JWT do usuário **e** faz trabalho privilegiado, usam-se **dois clientes**:
1. cliente **anon** apenas para `auth.getUser(token)`;
2. cliente **service role** apenas para operações privilegiadas de banco.

Nunca se chama `auth.getUser` no cliente service role. (`gateway-admin` segue este padrão.)

## 9. Frontend não é autoridade

- O React **não** valida credenciais M2M, **não** gera token e **não** hasheia token.
- Ele apenas **administra** (registrar/listar/revogar/visualizar) via Admin API e **simula** um connector enviando o token ao Gateway.
- A barreira de segurança nunca é o frontend — é RLS + autenticação server-side.

## 10. Deploy futuro na AWS

Gateway Python/FastAPI alvo: stateless atrás de Application Load Balancer, com health checks
(`/health/live`, `/health/ready`), configuração por ambiente, logs estruturados e graceful
shutdown para rolling deployments. Dados críticos sempre persistidos (RDS Multi-AZ + S3),
processamento assíncrono (SQS/EventBridge + workers). Ver `SCALING_ARCHITECTURE.md`.