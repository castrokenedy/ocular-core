# OCULAR Gateway — Auditoria de schema (Sprint 04B)

## 1. Estado: **não executada contra o Supabase real**

Não havia credencial de banco do Supabase disponível nesta sprint. O repositório tem apenas
`VITE_PUBLIC_SUPABASE_URL` e a publishable key (`sb_publishable_…`), que servem à API REST
pública protegida por RLS e **não** dão acesso ao PostgreSQL. Nenhuma conexão foi feita ao
projeto Supabase e **nenhum resultado abaixo descreve o banco de produção**.

O que existe hoje:

| Item | Estado |
| --- | --- |
| Ferramenta de auditoria read-only (`scripts/audit_schema.py`) | pronta e testada |
| Execução contra banco **local** (docker, `alembic upgrade head`) | feita: **0 FAIL** (§5) |
| Execução contra **Supabase** | **PENDENTE** — precisa de credencial de leitura |
| Reconciliação das migrations com o schema real | **PENDENTE** — depende da auditoria |

## 2. Como executar contra o Supabase

1. Obter a connection string **direta** (porta 5432, não o pooler 6543) em Supabase →
   Project Settings → Database. Usar um usuário com leitura do catálogo; a auditoria só roda
   `SELECT` em `information_schema`/`pg_catalog` dentro de uma transação `READ ONLY`.
2. Não gravar a URL em arquivo versionado. Exportar só na sessão:

```bash
cd gateway
export DATABASE_URL='postgresql+asyncpg://postgres.<ref>:<senha>@db.<ref>.supabase.co:5432/postgres'
python -m scripts.audit_schema --markdown --output ../supabase-schema-audit.md
echo "exit=$?"     # 0 = sem FAIL · 1 = incompatibilidades · 2 = uso incorreto
unset DATABASE_URL
```

Windows (PowerShell):

```powershell
$env:DATABASE_URL = 'postgresql+asyncpg://...'
.venv\Scripts\python -m scripts.audit_schema --markdown --output ..\supabase-schema-audit.md
Remove-Item Env:DATABASE_URL
```

Alternativa sem expor a URL em comando/histórico do shell: gravar `DATABASE_URL=...` em
`gateway/.env.audit` (ignorado pelo git) e rodar
`python -m scripts.audit_schema --markdown --env-file .env.audit --output audit.md`.

Conexão Supabase: o host direto `db.<ref>.supabase.co` é só IPv6; em rede IPv4 usar o
**Session pooler** (`aws-0-<região>.pooler.supabase.com:5432`, usuário `postgres.<ref>`).
Acrescentar `?ssl=require` à URL (`postgresql+asyncpg://…/postgres?ssl=require`).

Garantias de read-only: a sessão abre com `default_transaction_read_only=on` e cada transação
com `SET TRANSACTION READ ONLY`; o script só lê o catálogo e **agregados** (contagens por
`role`/`status`/`scope`), nunca linhas, tokens, hashes ou PHI. O relatório inclui também
compatibilidade com 0001–0004 (role conectada, CREATEROLE, donos das tabelas, policies
RESTRICTIVE/PUBLIC, grants a PUBLIC, nomes de índices/funções já usados) e o perfil de
`org_members.role`.

3. Anexar o relatório gerado a este documento (seção 6), revisar cada `FAIL`/`WARN` e só então
   seguir o procedimento de reconciliação (§4). O relatório contém nomes de colunas, constraints e
   policies — nenhum dado de paciente.

## 3. O que a auditoria verifica

Para `connectors`, `connector_credentials`, `ingestion_sessions`, `processing_jobs`,
`event_log`, `audit_logs` (+ `org_members` e `organizations`, usadas indiretamente):

| Verificação | Regra | Nível |
| --- | --- | --- |
| Tabela existe | ausente → | FAIL (`organizations`: WARN) |
| Colunas | ausente → FAIL; colunas das migrations 0002/0003 ausentes → WARN (são aditivas) | FAIL/WARN |
| Tipos | uuid, timestamptz, integer, double/numeric, jsonb, text compatíveis com os models | FAIL |
| Nullability/defaults | coluna `NOT NULL` sem default que o Gateway pode deixar vazia → WARN; coluna extra `NOT NULL` sem default (quebraria inserts) → WARN | WARN |
| PK | ausente → | FAIL |
| FK | listadas no inventário | INFO |
| Unique | `(organization_id, idempotency_key)` e `(token_hash)` precisam ser únicos e **não parciais** | FAIL |
| Índices | listados no inventário | INFO |
| CHECK | se restringe `status`, precisa admitir **todos** os valores que o Gateway grava (`disabled`, `expired`, `queued`, …) | FAIL |
| RLS | desligado → WARN; lista todas as policies e quantas são do `ocular_gateway` | WARN/INFO |
| Role conectada | superuser/BYPASSRLS → WARN (ok para auditar, não para rodar o Gateway); RLS ligado sem a role `ocular_gateway` → FAIL | WARN/FAIL |

Pontos com maior probabilidade de divergência no Supabase (a confirmar):

- **CHECK em `connectors.status`**: o frontend não conhece `disabled`; se existir uma CHECK, ela
  provavelmente não aceita `disabled` (Admin API `disable` falharia).
- **CHECK em `ingestion_sessions.status`**: o frontend tem `duplicate` e não tem `expired`.
- **`org_members`**: colunas reais (`role`? `id`?) e valores de `role` usados (a Admin API aceita
  `ADMIN_ALLOWED_ROLES=owner,admin` por padrão).
- **Tipos**: `entity_id`/`aggregate_id` podem ser `text` em vez de `uuid`.
- **`ingestion_sessions_idem_uniq`**: pode ser índice parcial (`WHERE idempotency_key IS NOT NULL`).
- **Colunas extras NOT NULL** criadas pela plataforma depois da Sprint 04A.

## 4. Estratégia de migração

```
Banco existente (Supabase/RDS com dados)        Banco novo (dev, CI, testes)
─────────────────────────────────────────        ────────────────────────────
1. audit_schema (read-only)                      alembic upgrade head
2. reconciliar: cada FAIL vira uma migration
   versionada nova (ex.: 0005_reconcile_*),
   nunca edição da baseline
3. alembic stamp 0001_baseline
4. alembic upgrade head   (0002 → 0003 → 0004 → 0005…)
5. audit_schema de novo → 0 FAIL
```

Regras:

- **Nunca** executar `0001_baseline` contra um banco com dados. Ele só contém
  `CREATE … IF NOT EXISTS` (seria no-op), mas o `stamp` deixa explícito que o baseline descreve
  tabelas que o Gateway não criou. O downgrade do baseline é proibido (levanta erro).
- Toda mudança nova ganha revisão Alembic própria. Nada de alterar schema pelo painel.
- Migrations só aditivas em tabelas vivas: `ADD COLUMN` nullable, `CREATE INDEX CONCURRENTLY`
  (0003), policies com escopo `TO ocular_gateway` (0004). Sem `DROP`, sem troca de tipo,
  sem backfill bloqueante.
- A tabela de versão é `gateway_alembic_version`, separada da do Supabase.
- Ordem sugerida em produção: janela sem deploy do adapter TS → `stamp` → `upgrade` →
  auditoria → deploy do Gateway com a role restrita.

### Revisões existentes

| Revisão | Conteúdo | Em banco existente |
| --- | --- | --- |
| `0001_baseline` | tabelas do pipeline (`IF NOT EXISTS`), downgrade proibido | `stamp` (não executar) |
| `0002_gateway_columns` | `ingestion_sessions.request_fingerprint`, `processing_jobs.correlation_id` | executar |
| `0003_credential_expiry_and_admin` | `connector_credentials.expires_at`; `org_members` (`IF NOT EXISTS`, no-op no Supabase); índice `ix_processing_jobs_entity` (CONCURRENTLY) | executar |
| `0004_gateway_role_and_rls` | role `ocular_gateway` NOLOGIN, grants mínimos, funções de contexto, policies `TO ocular_gateway`, `ENABLE RLS` | executar **após** revisar as policies existentes (docs/DATABASE_SECURITY.md) |

## 5. Referência: execução contra o banco local (NÃO é o Supabase)

Banco `ocular` do `docker compose` após `alembic upgrade head`, conectado como o superusuário
local `ocular`:

- **OK 18 · INFO 8 · WARN 2 · FAIL 0**
- WARN `(role)`: a role conectada ignora RLS — esperado para auditoria; o Gateway deve rodar como
  membro de `ocular_gateway`.
- WARN `organizations`: RLS desligado — a tabela mínima do dev; no Supabase ela é da plataforma.
- `unique (organization_id, idempotency_key)` e `unique (token_hash)`: OK.
- Policies do `ocular_gateway` presentes em todas as tabelas do pipeline (ex.:
  `ocular_gateway_ingestion_sessions_select … USING (organization_id = gateway_ctx_organization_id())`).

Isso prova que a ferramenta funciona e que as migrations produzem um schema consistente. **Não diz
nada sobre o Supabase.** A mesma verificação roda nos testes (`test_schema_audit_passes_on_migrated_database`,
`test_audit_flags_check_constraints_that_reject_gateway_values`, `test_audit_is_read_only`).

## 6. Resultado contra o Supabase

_Pendente. Colar aqui o relatório gerado no §2 e registrar as decisões de reconciliação._
