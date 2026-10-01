# OCULAR GATEWAY — FOUNDATION STATUS (Sprint 04A)

Status real da fundação do Gateway. Não marcar como concluído o que for apenas
interface ou estrutura.

## Papel das camadas

| Camada | Papel | Estado |
| --- | --- | --- |
| **Readdy Backend Functions** | Adapter temporário de Gateway/API (funcional, hospedado, M2M server-side) | **TEMPORARY GATEWAY ADAPTER — ACTIVE** |
| **Python / FastAPI Gateway** | Ocular Gateway definitivo (desenvolvido externamente, deploy futuro na AWS) | **EXTERNAL SERVICE — PLANNED** |

> O adapter Readdy existe para manter o produto funcional enquanto o Gateway externo é
> desenvolvido. Ele **não** é a implementação definitiva. A arquitetura-alvo é:
>
> ```
> Connector ↓ Python/FastAPI Gateway ↓ Object Storage ↓ Queue ↓ Imaging Core ↓ CPU/GPU Workers
> ```

## Como o Gateway Python externo se conecta (importante)

**Não existe `DATABASE_URL`** disponível no Readdy Backend — ele é gerenciado e não expõe
conexão Postgres direta. O serviço externo **não** abre conexão TCP com o banco. O caminho
suportado é **HTTPS contra as Backend Functions** (`gateway-connector-api` / `gateway-admin`),
que são a porta de entrada server-side. Detalhes e headers em `GATEWAY_API_CONTRACT.md §11`.

## Endpoints implementados (adapter ativo)

Ambos deployados como Backend Functions:
- `gateway-connector-api` — superfície M2M (verify_jwt = false, auth por Connector Token).
- `gateway-admin` — superfície administrativa (verify_jwt = true, user JWT + org server-side).

| Rota | Estado |
| --- | --- |
| `GET /health/live` | ✅ |
| `GET /health/ready` (checagem de banco) | ✅ |
| `GET /api/v1/connectors/me` | ✅ |
| `POST /api/v1/connectors/heartbeat` | ✅ |
| `POST /api/v1/ingestion/sessions` (idempotente) | ✅ |
| `GET /api/v1/ingestion/sessions/{id}` | ✅ |
| `POST /api/v1/ingestion/sessions/{id}/complete` | ✅ |
| Admin: `connectors.register` / `connectors.revoke` / `credentials.issue` / `credentials.revoke` | ✅ |

## Checklist de aceitação

- [x] Autenticação machine-to-machine por Connector Token **no backend**
- [x] Validação server-side do token (hash SHA-256, comparação segura via lookup)
- [x] Identificação server-side de `connector_id` e `organization_id`
- [x] `organization_id` do cliente **nunca** é autoridade (cross-tenant rejeitado, HTTP 403)
- [x] Heartbeat real atualizando `last_seen_at`, `version`, `queue_depth`, `status` e `disk_usage`
- [x] Status efetivo derivado de `last_seen_at` (não se confia só no status enviado)
- [x] Criação real e idempotente de `ingestion_session` (constraint de banco + verificação)
- [x] Suporte a `Idempotency-Key` (obrigatório na criação)
- [x] Conclusão de sessão → cria `processing_job` (`dicom_validation`) com ACK rápido (202)
- [x] Máquina de estados com transições válidas (transição inválida → 409)
- [x] `request_id` + `correlation_id` em todas as requests (gerados/propagados)
- [x] Error model padronizado (código + mensagem + requestId + correlationId); sem stack trace
- [x] Logs estruturados (JSON) sem segredos, tokens, imagens ou conteúdo clínico
- [x] `audit_logs` para operações críticas (registro/revogação/emissão)
- [x] `event_log` para o pipeline (connector.*, ingestion.*, processing.job.*)
- [x] Tenant isolation por organização (RLS + resolução server-side)
- [x] Credencial **revogada deixa de funcionar imediatamente**
- [x] Frontend **não** implementa autenticação de connector (removida do browser)
- [x] Contratos estáveis documentados (`GATEWAY_API_CONTRACT.md`)
- [x] Build do frontend passando

## O que mudou no frontend (migração M2M → backend)

- Removido do browser: geração de token, hashing e **validação de credencial**.
- `src/services/connectors.service.ts` agora só lê (RLS) e delega escritas ao **Admin API**.
- `src/services/ingestion.service.ts` virou somente-leitura (a criação de sessão é do Gateway).
- Novo **Simulador do Connector** (`SimulatorPanel`) reproduz o conector real enviando o token
  ao Gateway — toda a autenticação acontece server-side.
- `TestCredentialModal` (validação no cliente) foi removido.

## Limitações restantes (não concluídas — não marcar como pronto)

- [ ] Python/FastAPI Gateway não implementado nesta sprint (será externo).
- [ ] Autenticação de serviço para a Admin API no futuro Gateway (contrato já definido).
- [ ] Rate limiting (ponto arquitetural preparado; bloqueio ainda não aplicado).
- [ ] Rate limit / quota por connector/organização/endpoint.
- [ ] SQS/EventBridge/Redis reais e workers CPU/GPU (jobs são registrados, não executados).
- [ ] Storage abstraction / presigned upload (documentado, não implementado).
- [ ] CORS com allowlist explícita de produção (hoje reflete a Origin para manter o admin funcional).

## Fluxo de teste manual (Sprint 04A)

1. Login.
2. **Conectores** → Registrar conector → copiar o token `oc_live_…`.
3. Aba **Simulador** → colar o token → **Identificar/validar** (mostra connector + organização).
4. **Enviar heartbeat** → status/saúde atualizados no backend.
5. **Criar sessão (idempotente)** com uma Idempotency-Key.
6. Criar **de novo com a mesma chave** → "nenhuma duplicata criada".
7. **Concluir ingestão** → 202 + `processingJobId` (ver na aba **Processamento**).
8. Conferir a **aba Ingestão** (sessão com status `processing`).
9. Revogar a credencial (Conectores → Credenciais) → **Identificar/validar** novamente → recusado.
10. Recarregar o navegador → tudo persiste.

Sem nenhuma lógica de autenticação de connector no React.