# OCULAR Gateway v0.2 — Segurança

Complementa [`../../SECURITY_ARCHITECTURE.md`](../../SECURITY_ARCHITECTURE.md). Cada controle
abaixo aponta o código e o teste que o comprovam.

## 1. Autenticação de connector

| Controle | Código | Teste |
| --- | --- | --- |
| Só `Authorization: Bearer`; scheme case-insensitive | `app/core/security.py` | `test_auth.py::test_invalid_token_is_unauthorized` |
| Pré-checagem sintática (prefixo aceito, charset, ≤ 256 chars) antes de tocar no banco | `is_well_formed_token` | idem |
| Token nunca armazenado; lookup por `token_hash` (SHA-256 hex, índice único) | `services/auth.py` | `test_domain.py::test_token_hash_is_compatible_with_ts_adapter` |
| Credencial `status != active` **ou** `revoked_at` preenchido → `CONNECTOR_REVOKED` | `services/auth.py` | `test_revoked_credential_is_rejected`, `test_credential_with_revoked_at_is_rejected_even_if_status_active` |
| Revogação imediata (sem cache) | lookup a cada request | `test_revocation_takes_effect_immediately` |
| Connector `revoked` → `CONNECTOR_REVOKED`; `disabled` → `CONNECTOR_DISABLED` | `services/auth.py` | `test_revoked_connector_is_rejected`, `test_disabled_connector_is_rejected` |
| Credencial e connector de organizações diferentes → recusado | `services/auth.py` | `test_credential_bridging_two_tenants_is_rejected` |
| `last_used_at` atualizado | `repositories/connectors.py` | `test_me_returns_server_side_identity` |
| Credencial expirada (`expires_at ≤ agora`) → 401 `CONNECTOR_CREDENTIAL_EXPIRED`; revogação tem precedência | `services/auth.py` | `test_expired_credential_is_rejected`, `test_revocation_takes_precedence_over_expiry` |
| Cada rota exige seu scope; sem wildcard; credencial sem scope válido não acessa nada → 403 `INSUFFICIENT_SCOPE` | `domain/connectors/scopes.py`, `api/dependencies.py::require_scope` | `test_each_route_requires_its_own_scope`, `test_credential_without_valid_scope_is_denied_everywhere` |
| Scope legado `ingest` → só os 5 scopes explícitos, desligável (`LEGACY_INGEST_SCOPE_ENABLED`) | `parse_scopes` | `test_legacy_ingest_scope_can_be_switched_off` |
| Scope não fura tenant | — | `test_scope_does_not_bypass_tenant_isolation` |

## 1b. Admin API (user JWT)

| Controle | Código | Teste |
| --- | --- | --- |
| Sem login próprio: só **verifica** o JWT do provedor existente (assinatura, `exp`, `iss`, `aud`, `sub` UUID; leeway 30 s) | `core/admin_auth.py` | `test_invalid_jwts_are_rejected` |
| `alg: none` e *algorithm confusion* (HS256 assinado com a chave pública RSA) recusados; `none` proibido na configuração | idem | `test_invalid_jwts_are_rejected`, `test_verifier_config_from_settings` |
| JWKS (RS256/ES256) com cache e timeout; HS256 legado só com segredo ≥ 32 chars; segredo vazio = não configurado | idem, `core/config.py` | `test_blank_or_weak_hs256_secret_is_never_used`, `test_hs256_legacy_secret_works_when_configured` |
| Sem configuração → falha fechada (401) | `DisabledAdminTokenVerifier` | `test_admin_auth_fails_closed_when_not_configured` |
| Organização só via `org_members`; **sem fallback** para organização padrão; várias orgs → `X-Organization-ID` validado contra as memberships; role em `ADMIN_ALLOWED_ROLES` | `services/admin.py` | `test_user_without_membership_is_forbidden`, `test_member_role_not_allowed`, `test_multi_org_user_must_choose_and_only_own_orgs`, `test_org_header_cannot_escalate_single_org_admin` |
| Recurso de outra organização → 404 `NOT_FOUND`, sem efeito | idem | `test_other_org_resources_are_not_found` |
| Token em texto puro **uma única vez** (resposta de criação, `no-store`); só `token_hash` persistido; listagens sem token nem hash | idem, `schemas/admin.py` | `test_register_returns_token_once_and_stores_only_hash` |
| Toda mutação gera evento + auditoria com `user_id` | `AdminService._record` | idem |

Por que SHA-256 sem salt/KDF: o token tem 256 bits de entropia do CSPRNG; não há ataque de
dicionário viável e o hash precisa ser determinístico para o lookup por índice. É o mesmo
esquema do adapter, o que mantém os tokens já emitidos válidos.

## 2. Isolamento de tenant

- `organization_id` vem **só** da credencial. Um `organizationId`/`organization_id` no corpo que
  diverge → 403 (`test_create_session_rejects_foreign_organization_id`,
  `test_heartbeat_rejects_foreign_organization_id`).
- Todo repository de tenant filtra por `organization_id` do contexto.
- Recurso de outra organização é **indistinguível** de inexistente: mesmo status, código e
  mensagem (`test_cross_tenant_session_read_is_indistinguishable_from_missing`,
  `test_complete_cross_tenant_is_not_found_and_changes_nothing`). Id malformado também → 404.
- `Idempotency-Key` é escopada por organização: a mesma chave em outra clínica cria outra sessão
  (`test_same_key_in_different_organizations_is_independent`).

**Banco (defesa em profundidade)**: role `ocular_gateway` sem BYPASSRLS, grants mínimos e
policies RLS que leem o contexto de tenant gravado com `SET LOCAL` em cada transação. Sem contexto,
nada é visível. Testado no banco local rodando o Gateway como essa role
(`tests/test_database_security.py`); **ainda não aplicado ao Supabase**. Detalhes em
[DATABASE_SECURITY.md](DATABASE_SECURITY.md). (Isto substitui a recomendação da v0.1 de uma role
com BYPASSRLS.)

## 3. Entrada

- Limite de corpo `MAX_JSON_BODY_BYTES` (256 KiB), tanto por `Content-Length` quanto por bytes
  recebidos em streaming → 413 `PAYLOAD_TOO_LARGE` (`test_payload_too_large*`).
- Validação Pydantic de tipos e faixas; mensagens de erro citam o campo e **nunca ecoam o valor**
  (pode ser dado clínico).
- `X-Request-ID`/`X-Correlation-ID` do cliente só são aceitos se `[A-Za-z0-9._:-]{1,128}`; caso
  contrário são substituídos (evita injeção em logs) — `test_unsafe_client_ids_are_replaced`.

## 4. Saída e erros

- Envelope padronizado; 500 nunca contém stack trace nem mensagem interna
  (`test_unexpected_error_is_500_without_stack_trace`).
- Falha de banco → 503 `DATABASE_UNAVAILABLE` sem DSN/host/driver
  (`test_ready_503_when_database_down_without_leaking_details`).
- `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`; header `Server` removido;
  `/docs` e `/openapi.json` desligados por padrão (`EXPOSE_DOCS`).

## 5. Logs

JSON com `timestamp, level, service, environment, request_id, correlation_id, connector_id,
organization_id, event`. O código nunca passa token, header `Authorization`, imagem, DICOM ou
metadata clínica para o logger, e um filtro de redação troca por `[REDACTED]` chaves sensíveis
(`authorization`, `token`, `token_hash`, `password`, `database_url`, `patient`, `dicom`, `image`…)
caso alguém as passe. Testes: `test_logs_are_structured_and_never_contain_the_token`,
`test_redaction_of_sensitive_extra_fields`. Verificado também no container (0 ocorrências de
`Bearer` e de `token_hash` nos logs).

**PHI (DICOM)**: chaves `patient_id`, `patient_name`, `patient_birth_date`, `birth_date`,
`accession_number`, `*_description`, `dataset` também são redigidas. Os containers de PHI têm
`repr()` mascarado; logs de DICOM usam só UIDs, modalidade e SHA-256. O logger `pydicom` é isolado
e a validação de valores do pydicom desligada na leitura, porque ela registra o **valor** inválido
(`test_pydicom_never_leaks_phi_values_on_read`). A CLI não mostra PHI sem `--show-phi`, que é
recusado em staging/produção (`test_cli_show_phi_is_explicit_and_blocked_in_production`).

**Heartbeat**: métricas vão para o snapshot do connector e para o log, não para `event_log`
(sem crescimento ilimitado); só mudanças relevantes viram evento de domínio.

## 5b. Originais DICOM e object storage (Sprint 04C)

| Controle | Código | Teste |
| --- | --- | --- |
| Original imutável: `If-None-Match: *`; conteúdo diferente na mesma chave → recusado | `app/storage/s3.py` | `test_write_once_never_overwrites`, `test_concurrent_writers_of_one_key_keep_the_first_object`, `test_presigned_targets` (412) |
| Integridade: SHA-256 enviado como `x-amz-checksum-sha256` e verificado pelo servidor; HEAD confere; ETag nunca usado como checksum | idem | `test_wrong_checksum_is_rejected_by_the_server`, `test_checksum_is_not_the_etag` |
| Mesmo SOP com outro conteúdo → `DICOM_INSTANCE_CONFLICT`, nada sobrescrito | `services/dicom_ingestion.py` | `test_same_sop_different_checksum_is_an_explicit_conflict` |
| Chave do objeto só com UUIDs internos (sem nome, CPF, nascimento, UIDs do arquivo) | `imaging_original_key` | `test_imaging_key_contains_only_internal_uuids` |
| Logs, eventos, jobs, auditoria e saída da CLI sem PHI | idem, `app/cli.py` | `test_logs_events_jobs_and_audit_are_phi_free`, `test_cli_ingest_stored_replay_conflict_invalid` |
| Tabelas de imagem: role `ocular_gateway` sem DELETE/TRUNCATE; RLS por organização | migration `0005` | `test_ingestion_runs_as_the_least_privilege_role`, `test_gateway_role_cannot_delete_imaging_rows` |
| Local Lab: MinIO só em `127.0.0.1`, bucket privado e versionado; usuário do Gateway só Get/Put/List (sem delete) | `docker-compose.yml`, `local-lab/minio-init.sh` | verificado no lab (docs/LOCAL_LAB.md) |
| `S3_SECRET_ACCESS_KEY` é `SecretStr`; nunca logado | `core/config.py` | `test_secret_key_never_appears_in_settings_repr` |
| `STORAGE_PROVIDER=local` recusado em staging/produção; CLI de imagem recusada em produção | `storage/local.py`, `app/cli.py` | `test_local_storage_refuses_production`, `test_imaging_cli_refuses_production` |

## 6. Segredos e configuração

- Só variáveis de ambiente; `DATABASE_URL` é `SecretStr` (não aparece em `repr`/logs).
- `.env.example` sem valores reais; `.env` fora da imagem (`.dockerignore`) e do git.
- Guards de produção/staging: CORS `*` e logs não-JSON são recusados na inicialização.
- A CLI `create-dev-connector` se recusa a rodar em staging/produção
  (`test_dev_cli_refuses_production`).

## 7. Container

`python:3.12-slim` multi-stage; usuário não-root `10001`; código de propriedade do root
(somente leitura para o processo); `HEALTHCHECK` em `/health/live`; PID 1 = python (recebe
SIGTERM). No compose: `read_only: true` e `no-new-privileges`.

## 8. Repositório

- `.gitignore` na raiz e no Gateway: `.env`/`.env.*` (exceto `.env.example`), credenciais, chaves
  privadas e certificados (`*.pem`, `*.key`, `*.p12`, `*.pfx`, `*.crt`…), caches Python, venvs,
  exports `project-*.zip` (contêm um `.env`) e arquivos `*.dcm` (podem conter PHI; os testes
  geram DICOMs sintéticos em runtime).
- Auditoria do histórico (Sprint 04B): o único commit (`65e4dbe`, publicado em `origin/main`)
  contém 3 zips de export com um `.env` que tem `VITE_PUBLIC_SUPABASE_URL` e a **publishable key**
  (`sb_publishable_…`). Não foi encontrada service role, `sb_secret_`, chave privada, token
  `oc_live_` ou URL de banco com senha. A publishable key é pública por design (vai no bundle do
  frontend e depende de RLS); rotacionar é opcional, mas recomenda-se remover os zips do
  repositório.

## 9. Lacunas conhecidas (não implementado)

- Rate limiting / quota por connector e organização.
- mTLS entre connector e Gateway.
- Role/RLS da migration 0004 aplicadas ao Supabase (desenhadas e testadas só localmente).
- Admin API testada contra o JWKS real do Supabase.
- Expiração obrigatória / rotação automática de credenciais (hoje opcional por credencial).
