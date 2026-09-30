# OCULAR Gateway — Segurança do banco de dados

## 1. Três camadas independentes

| Camada | O que garante | Onde | Estado |
| --- | --- | --- | --- |
| **1. Isolamento na aplicação** | toda query de tenant filtra por `organization_id` resolvido server-side; outro tenant = 404 | `app/repositories/*`, `app/services/*` | implementado, testado |
| **2. Permissões do banco** | a role do Gateway só executa as operações que usa (sem DELETE/TRUNCATE; UPDATE por coluna; logs INSERT-only) | migration `0004` | implementado, testado **no banco local** |
| **3. RLS** | mesmo com bug na camada 1, o PostgreSQL só devolve/aceita linhas do tenant do contexto da transação; sem contexto, nada | migration `0004` + `app/core/db_context.py` | implementado, testado **no banco local** |

Uma falha em qualquer camada não basta para vazar dados de outra clínica.

**Não usamos BYPASSRLS** como solução padrão. BYPASSRLS só existe para a role que roda
migrations/auditoria (o owner das tabelas), nunca para o processo do Gateway.

## 2. Roles

```
ocular_gateway          NOLOGIN · NOSUPERUSER · NOBYPASSRLS   (criada pela migration 0004)
   ▲ membro
ocular_gateway_app      LOGIN · senha no Secrets Manager      (criada pelo operador, fora do git)
```

```sql
-- executado pelo DBA/owner, uma vez por ambiente (a senha nunca vai para o git)
CREATE ROLE ocular_gateway_app LOGIN PASSWORD '<Secrets Manager>'
  NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
GRANT ocular_gateway TO ocular_gateway_app;
```

O `DATABASE_URL` do Gateway usa `ocular_gateway_app`. Migrations e `audit_schema` usam o owner.

### Grants (least privilege)

| Tabela | SELECT | INSERT | UPDATE (colunas) | DELETE |
| --- | --- | --- | --- | --- |
| `connectors` | ✔ | ✔ | `last_seen_at, updated_at, status, version, queue_depth, disk_usage, devices_detected` | ✘ |
| `connector_credentials` | ✔ | ✔ | `last_used_at, status, revoked_at` | ✘ |
| `ingestion_sessions` | ✔ | ✔ | `status, last_activity_at, updated_at` | ✘ |
| `processing_jobs` | ✔ | ✔ | ✘ | ✘ |
| `event_log` | ✘ | ✔ | ✘ | ✘ |
| `audit_logs` | ✘ | ✔ | ✘ | ✘ |
| `org_members` | colunas `organization_id, user_id, role, created_at` | ✘ | ✘ | ✘ |
| `organizations` | ✘ (FKs são verificadas pelo PostgreSQL sem precisar de grant) | ✘ | ✘ | ✘ |

Consequências de design no código: `event_log`/`audit_logs` são mapeados com
`eager_defaults=False` (INSERT sem `RETURNING`, que exigiria SELECT); `token_hash` e
`organization_id` não podem ser alterados pela role.

## 3. Contexto de tenant na transação

O Gateway grava o contexto autenticado como settings **locais à transação**:

```sql
SELECT set_config('app.organization_id', '<uuid>', true);   -- true = SET LOCAL
SELECT set_config('app.token_hash',      '<sha256>', true);  -- só na autenticação
SELECT set_config('app.user_id',         '<uuid>', true);    -- só na Admin API
```

- `true` (local): o valor morre no fim da transação. Com PgBouncer/Supavisor em modo transação,
  a próxima request que pegar a mesma conexão **não herda** o contexto. Teste:
  `test_transaction_local_context_does_not_leak`.
- Os valores ficam em `Session.info` e um listener `after_begin` os reaplica em **toda** transação
  da request (uma request tem mais de uma: autenticação e depois o caso de uso).
- As policies leem por funções `STABLE`, por exemplo
  `gateway_ctx_organization_id() = NULLIF(current_setting('app.organization_id', true), '')::uuid`.
  O `NULLIF` trata o `''` que sobra depois de uma transação como "sem contexto", sem erro de cast.
  **Sem contexto, nenhuma policy casa (fail closed).**

### Ordem na autenticação (compatível com RLS)

1. `app.token_hash = sha256(token)` → a policy de `connector_credentials` deixa ver **somente** a
   credencial daquele hash;
2. `app.organization_id = credential.organization_id` → o resto (connector, sessões, jobs) fica
   visível só para aquele tenant;
3. `last_used_at` é atualizado pela mesma policy.

### Policies (todas `PERMISSIVE … TO ocular_gateway`)

| Tabela | SELECT | INSERT (WITH CHECK) | UPDATE |
| --- | --- | --- | --- |
| `connectors` | `org = ctx_org` | `org = ctx_org` | `org = ctx_org` |
| `connector_credentials` | `token_hash = ctx_token OR org = ctx_org` | `org = ctx_org` | `token_hash = ctx_token OR org = ctx_org` |
| `ingestion_sessions` | `org = ctx_org` | `org = ctx_org` | `org = ctx_org` |
| `processing_jobs` | `org = ctx_org` | `org = ctx_org` | — |
| `event_log` / `audit_logs` | — | `org = ctx_org` | — |
| `org_members` | `user_id = ctx_user` | — | — |

Por serem restritas `TO ocular_gateway`, as policies não mudam nada para as roles do Supabase
(`anon`, `authenticated`, `service_role`) nem para o frontend: policies permissivas só se somam
para a role nomeada.

## 4. O que foi provado (banco local, `tests/test_database_security.py`)

O Gateway roda conectado como `ocular_gateway_app_test` (membro de `ocular_gateway`, sem
BYPASSRLS):

- fluxo completo do connector (me, heartbeat, create, retry, get, complete, replay) — ok;
- Admin API (register, list, revoke credential, disable) — ok;
- cross-tenant: o app devolve 404 **e** um `SELECT` sem `WHERE`, com o contexto de outra
  organização, devolve 0 linhas;
- sem contexto: 0 linhas em `connectors`, `connector_credentials`, `ingestion_sessions`,
  `processing_jobs`;
- a credencial só aparece pelo próprio `token_hash`;
- INSERT em outra organização → erro de RLS;
- `DELETE`, `TRUNCATE`, `UPDATE token_hash`, `UPDATE organization_id`, `SELECT event_log/audit_logs/organizations`
  → `permission denied`.

## 5. Integração com o Supabase — o que falta

A migration `0004` foi escrita para coexistir com o RLS atual do Supabase, mas **não foi aplicada
nem testada contra ele** (sem acesso nesta sprint). Antes de aplicar:

1. Rodar `audit_schema` e ler as policies existentes (seção "Inventário").
2. Confirmar se alguma policy existente é `RESTRICTIVE`. Restritivas se aplicam a **todas** as
   roles e podem bloquear o `ocular_gateway` (ex.: `is_org_member()` depende de `auth.uid()`, que é
   NULL para o Gateway). Se houver, a correção é uma migration nova que escopa essa policy a
   `authenticated`.
3. Confirmar que o owner que roda as migrations tem `CREATEROLE` (no Supabase, `postgres` tem).
4. Criar `ocular_gateway_app` (§2) e trocar o `DATABASE_URL` do Gateway.
5. Rodar os testes de segurança contra uma **branch/cópia** do banco antes de produção.

Até isso acontecer, o Gateway continua protegido pela camada 1 (isolamento na aplicação, testado).
**Rodar contra o Supabase com o usuário `postgres` ou `service_role` desliga as camadas 2 e 3**:
aceitável só para validação em ambiente não produtivo.

## 6. Outras recomendações

- Conexão por pooler em modo transação: `DB_DISABLE_PREPARED_STATEMENTS=true` (o contexto `SET LOCAL`
  é compatível com esse modo).
- `statement_timeout` já é aplicado por conexão (`DB_STATEMENT_TIMEOUT_MS`).
- Senha de `ocular_gateway_app` rotacionada pelo Secrets Manager; TLS obrigatório (`sslmode=require`
  no RDS/Supabase).
- Não conceder `ocular_gateway` a humanos. Acesso humano ao banco de produção passa por role de
  leitura auditada.
