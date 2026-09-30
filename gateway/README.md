# OCULAR Gateway v0.2

Implementação de referência (Python/FastAPI) do contrato
[`GATEWAY_API_CONTRACT.md`](../GATEWAY_API_CONTRACT.md) v1.1:

- autenticação M2M de connectors com **scopes** e **expiração** de credencial;
- heartbeat (telemetria), sessões de ingestão idempotentes, `complete` **idempotente** →
  `processing_jobs`;
- **Admin API** (JWT do provedor de identidade existente): connectors e credenciais;
- defesa em profundidade no banco: role `ocular_gateway` (least privilege) + RLS por transação;
- **fundação DICOM**: leitura read-only, SHA-256, validação, metadata com PHI isolada,
  Study/Series/Instance, entrada de matching de paciente; CLI `inspect-dicom`.

**Fora do escopo:** C-STORE/pynetdicom, Worklist, DICOMweb, thumbnails, OpenCV, RetiSync, IA,
GPU, SQS/EventBridge, deploy AWS.

| Documento | Conteúdo |
| --- | --- |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | camadas, idempotência, state machine, eventos, storage, migrations |
| [docs/SECURITY.md](docs/SECURITY.md) | controles de segurança e os testes que os comprovam |
| [docs/API_COMPATIBILITY.md](docs/API_COMPATIBILITY.md) | estado por endpoint, mudanças v1.1, o que o adapter/frontend precisam mudar |
| [docs/DATABASE_SECURITY.md](docs/DATABASE_SECURITY.md) | role, grants, RLS, contexto `SET LOCAL` |
| [docs/DATABASE_SCHEMA_AUDIT.md](docs/DATABASE_SCHEMA_AUDIT.md) | auditoria de schema (Supabase: **pendente**) e estratégia de migração |
| [docs/DICOM_PIPELINE.md](docs/DICOM_PIPELINE.md) | pipeline DICOM, validação, PHI, CLI |

## Rodar com Docker

```bash
cd gateway
docker compose up -d --build        # postgres → migrate (alembic upgrade head) → gateway :8000

curl http://localhost:8000/health/live
curl http://localhost:8000/health/ready

# credencial de desenvolvimento (token exibido uma única vez; bloqueado em staging/produção)
docker compose exec gateway python -m app.cli create-dev-connector --org-name "Clínica Demo"

TOKEN=oc_live_...
curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/v1/connectors/me
curl -X POST -H "Authorization: Bearer $TOKEN" -H "Idempotency-Key: exam-0001" \
     -H "Content-Type: application/json" \
     -d '{"studyInstanceUID":"1.2.826.0.1.3680043.8.498.1","expectedInstances":128,"source":"dicom"}' \
     http://localhost:8000/api/v1/ingestion/sessions                # 201; repetir → 200
curl -X POST -H "Authorization: Bearer $TOKEN" \
     http://localhost:8000/api/v1/ingestion/sessions/<id>/complete  # 202; repetir → 202 duplicated

# DICOM (arquivo sintético, sem dados reais)
docker compose exec gateway sh -c \
  'python -m scripts.synthetic_dicom /tmp/sample.dcm && python -m app.cli inspect-dicom /tmp/sample.dcm'
```

## Desenvolvimento local

```bash
cd gateway
python3.12 -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
docker compose up -d postgres                               # PostgreSQL em 127.0.0.1:55432

ruff check . && ruff format --check .
mypy                                                        # strict
pytest                                                      # PostgreSQL real

python -m scripts.synthetic_dicom sample.dcm --frames 3
python -m app.cli inspect-dicom sample.dcm                  # sem PHI
python -m app.cli inspect-dicom sample.dcm --json
OCULAR_ENV=development python -m app.cli inspect-dicom sample.dcm --show-phi   # só dev
```

Os testes recriam o banco `ocular_gateway_test` via Alembic em `TEST_DATABASE_URL` (padrão: o
Postgres do compose) e criam uma role de login de teste membro de `ocular_gateway` para provar o
RLS. Precisam de PostgreSQL real.

## Banco existente (Supabase / RDS)

Nunca executar o baseline num banco com dados:

```bash
DATABASE_URL=postgresql+asyncpg://... python -m scripts.audit_schema --markdown --output audit.md
# reconciliar FAILs com migrations novas
alembic stamp 0001_baseline
alembic upgrade head
```

Ver [docs/DATABASE_SCHEMA_AUDIT.md](docs/DATABASE_SCHEMA_AUDIT.md) e
[docs/DATABASE_SECURITY.md](docs/DATABASE_SECURITY.md).

## Configuração

Todas as variáveis estão em [`.env.example`](.env.example). Obrigatória: `DATABASE_URL`.
Admin API: `ADMIN_JWT_ISSUER` + `ADMIN_JWT_JWKS_URL` (sem elas, falha fechada com 401).
Staging/produção: `LOG_FORMAT=json`, sem `*` em `CORS_ALLOW_ORIGINS`, `DATABASE_URL` com uma role
membro de `ocular_gateway` (nunca `postgres`/service role).
