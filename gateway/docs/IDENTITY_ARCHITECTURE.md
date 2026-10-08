# OCULAR — Identity Architecture

> **Princípio.** O Identity Provider responde *"quem é este usuário?"*. O OCULAR responde
> *"a quais organizações ele pertence e o que pode acessar?"*.

| Camada | Estado | Responsável |
| --- | --- | --- |
| Autenticação (identidade) | **TEMPORÁRIO:** Remote Identity Adapter (`ADMIN_AUTH_MODE=remote`) | Identity Provider atual (Supabase/Readdy) |
| Autenticação (identidade) | **ALVO:** OIDC/JWKS (`ADMIN_AUTH_MODE=jwks`) | Identity Provider com chaves públicas |
| Autorização (organização, membership, role) | **PERMANENTE** | OCULAR PostgreSQL (`org_members`) |

O Supabase/Readdy **não** é autoridade de organização, membership, role, autorização,
pacientes, exames ou estudos. A plataforma de dados está descrita em
[ARCHITECTURE.md §1.1](ARCHITECTURE.md).

## 1. Fluxo

```
Frontend ──login──▶ Identity Provider ──access token (JWT)──▶ Frontend
Frontend ──Authorization: Bearer <JWT>──▶ Gateway
Gateway: autenticação (modo explícito) ─▶ subject (UUID = claim sub)
Gateway: subject ─▶ org_members (OCULAR PostgreSQL, RLS) ─▶ organização ─▶ role
Gateway: VIEWER_ALLOWED_ROLES / ADMIN_ALLOWED_ROLES ─▶ recurso da organização
```

- O resultado da autenticação é **apenas o subject** (`AdminIdentity.user_id`). E-mail, nome,
  `role` do token e metadata do provider são ignorados.
- Organização: 0 memberships → 403. 1 → usada (o `X-Organization-ID` é opcional e, se vier,
  precisa ser ela). 2 ou mais → `X-Organization-ID` obrigatório (sem ele, 400), e só pode
  escolher entre as próprias organizações (fora delas, 403). O cabeçalho **seleciona**, nunca
  concede acesso.
- Recurso de outra organização → 404. Nenhuma membership é criada automaticamente.

## 2. Modos de autenticação (`ADMIN_AUTH_MODE`)

Cada ambiente escolhe **explicitamente** um modo. Não há detecção automática nem fallback entre
modos.

### `jwks` (padrão; alvo)

`JwtAdminTokenVerifier`: verificação local da assinatura (chave do JWKS por `kid`, RS256/ES256;
ou segredo HS256 **só de desenvolvimento**), `exp`, `iss` (igualdade exata), `aud` e `sub`
UUID. Configuração: `ADMIN_JWT_ISSUER`, `ADMIN_JWT_JWKS_URL`, `ADMIN_JWT_ALGORITHMS`,
`ADMIN_JWT_AUDIENCE` e, apenas no Local Lab, `ADMIN_JWT_HS256_SECRET`.

### `remote` (TEMPORÁRIO)

Por que existe: o provider atual emite tokens **HS256 sem `kid` e sem `iss`**, e o JWKS dele
exige o cabeçalho `apikey`. Validar localmente exigiria copiar o segredo JWT do projeto (quem
o tem emite token para qualquer usuário). O adapter evita isso perguntando ao próprio provider.

`RemoteIdentityVerifier`:

1. Lê o payload **não verificado** apenas para pré-checagens: `sub` UUID, `aud` igual a
   `ADMIN_JWT_AUDIENCE` e `exp` presente e futuro. Isso não autentica ninguém.
2. `GET ADMIN_REMOTE_AUTH_URL` com `Authorization: Bearer <token>` e `apikey:
   ADMIN_REMOTE_AUTH_APIKEY` (a chave **pública** do provider, a mesma que o frontend já usa).
   Para o Supabase: `GET <SUPABASE_URL>/auth/v1/user`.
3. Só HTTP 200 com JSON cujo `id` é UUID **igual ao `sub`** autentica.
4. Cache em memória por instância, com chave SHA-256(token), nunca o token. Validade
   `min(ADMIN_REMOTE_AUTH_CACHE_TTL_SECONDS, exp − agora)`: nunca ultrapassa o `exp`.
5. Falha fechada (401): timeout (`ADMIN_REMOTE_AUTH_TIMEOUT_SECONDS`, padrão 3 s), erro de
   conexão, 401/403/4xx/5xx do provider, JSON inválido, `id` ausente ou inválido, `id ≠ sub`,
   `aud` incorreta, `exp` ausente ou vencido.

| Variável | Padrão | Observação |
| --- | --- | --- |
| `ADMIN_AUTH_MODE` | `jwks` | `remote` exige `ADMIN_REMOTE_AUTH_URL` (https fora de desenvolvimento) |
| `ADMIN_REMOTE_AUTH_URL` | — | endpoint userinfo do provider |
| `ADMIN_REMOTE_AUTH_APIKEY` | — | chave **pública**. **Nunca** service-role, segredo JWT ou senha |
| `ADMIN_REMOTE_AUTH_TIMEOUT_SECONDS` | `3` | |
| `ADMIN_REMOTE_AUTH_CACHE_TTL_SECONDS` | `60` | limitado pelo `exp` do token |
| `ADMIN_JWT_AUDIENCE` | `authenticated` | conferida nos dois modos |

Logs (sem token, `Authorization`, apikey, payload, e-mail nem subject):
`remote_auth.success`, `remote_auth.cache_hit` (debug), `remote_auth.rejected` (com `reason`
e, quando houver, `provider_status`), `remote_auth.timeout`, `remote_auth.provider_error`.

Custos aceitos nesta fase: uma chamada ao provider por token novo (no máximo uma a cada
`CACHE_TTL` por token e instância), e o Gateway depende da disponibilidade do provider (falha
fechada). Cache local por instância, sem Redis. A revogação de sessão no provider leva até
`CACHE_TTL` para valer.

## 3. Membership de desenvolvimento

```bash
docker compose exec gateway python -m app.cli create-dev-membership \
  --user-id <sub do token> --org-id 0c0de000-0000-4000-8000-00000000001a --role physician
```

Exige organização existente e role conhecido (`VIEWER_ALLOWED_ROLES` ∪ `ADMIN_ALLOWED_ROLES`).
Idempotente (`created`/`exists`); nunca altera um role existente (`conflict_other_role`, exit
4). Recusado em staging/produção. Não cria usuário nem usa e-mail.

## 4. Frontend

`src/services/ocularApi.client.ts` envia `Authorization: Bearer <access_token>` e **não** consulta
mais o Supabase para decidir a organização: nenhum `X-Organization-ID` é enviado, e o Gateway
resolve a única membership local. TODO(multi-org): Organization Context/Switcher obtido do
OCULAR, nunca do Supabase. `src/lib/org.ts` continua servindo apenas aos caminhos legados do
Readdy.

## 5. Paciente no Imaging Workspace

- `GET /api/v1/imaging/patients/{id}/summary` (Gateway → PostgreSQL OCULAR) é a **autoridade**
  de existência, acesso e identificação (nome, MRN, nascimento, sexo) do paciente na rota
  `/patients/:id/imaging`. O Supabase/Readdy **não participa** do gate de acesso: com o
  Gateway configurado, o frontend nem chama `usePatient` nessa rota.
- `name` é PII liberada de forma **mínima** ao role `ocular_gateway` (migration 0008), para a
  identificação clínica. O role lê de `patients` apenas `id, organization_id, name,
  medical_record_number, dob, sex`; `email`, `phone`, `notes` e `status` continuam
  inacessíveis (column grants; `SELECT *` é negado).
- Defesa em profundidade: usuário autenticado + membership local + role permitido +
  organização da membership (nunca enviada livremente pelo cliente) + RLS por organização +
  query do repositório filtrada pela organização. Outra organização → 404 idêntico a
  inexistente.
- Dívida: o Patient Workspace legado (`/patients`, `/patients/:id`, `patients.service.ts`)
  continua Supabase-first. No modo Gateway, o cabeçalho do Imaging Workspace omite o contador
  de exames (entidade Exam só existe no cadastro legado): nem consulta o Supabase nem deriva
  o número de estudos. "Estudos" e "Imagens" vêm da Viewer API.

## 6. Migração para o alvo

Quando houver um Identity Provider com OIDC/JWKS público: `ADMIN_AUTH_MODE=jwks`,
`ADMIN_JWT_ISSUER`/`ADMIN_JWT_JWKS_URL`/`ADMIN_JWT_ALGORITHMS` do novo provider, vazio
`ADMIN_JWT_HS256_SECRET`. A autorização (`org_members`) não muda; os `sub` precisam ser
mapeados para as memberships existentes.
