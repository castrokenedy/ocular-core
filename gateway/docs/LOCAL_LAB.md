# OCULAR Local Lab

Ambiente local reproduzível do backend: **PostgreSQL + MinIO (S3) + Gateway**. Tudo sobe com um
comando; o banco é criado só pelas migrations; nada é exposto além de `127.0.0.1`.

| Container | Imagem | Papel | Porta no host |
| --- | --- | --- | --- |
| `postgres` | `postgres:16-alpine` | banco do backend | `127.0.0.1:55432` |
| `minio` | `cgr.dev/chainguard/minio` | object storage S3 (originais DICOM) | API `127.0.0.1:59000`, console `127.0.0.1:59001` |
| `minio-init` | idem (usa `mc`) | *one-shot*: bucket privado + versionamento + usuário least-privilege | — |
| `migrate` | imagem do Gateway | *one-shot*: `alembic upgrade head` | — |
| `gateway` | imagem do Gateway | API FastAPI + CLI | `127.0.0.1:8000` |

As imagens oficiais `minio/minio` deixaram de ser publicadas; a Chainguard publica um build
mantido do mesmo servidor. Para usar outra: `MINIO_IMAGE=... docker compose up -d`.

Todas as credenciais do compose são **placeholders locais** (`*_local_only`), sobrescrevíveis
por `.env` (ver `.env.example`). Nunca use valores reais aqui.

## 1. Criar do zero

```bash
cd gateway
docker compose up -d --build
docker compose ps            # postgres/minio healthy · migrate/minio-init Exited (0) · gateway healthy
curl http://127.0.0.1:8000/health/ready
```

Ordem garantida por `depends_on`: `postgres` saudável → `migrate`; `minio` saudável →
`minio-init`; `gateway` só sobe depois dos dois *one-shots* terminarem com sucesso.

## 2. Gerar, ingerir e consultar um DICOM sintético

Dentro do container (sem instalar nada no host; `/tmp` é tmpfs):

```bash
docker compose exec gateway python -m app.cli generate-test-dicom /tmp/sample.dcm
docker compose exec gateway python -m app.cli ingest-dicom /tmp/sample.dcm        # status: stored
docker compose exec gateway python -m app.cli ingest-dicom /tmp/sample.dcm        # status: duplicate
docker compose exec gateway python -m app.cli show-study <study_id> --verify-storage
```

- O arquivo sintético tem identidade fictícia (`OCULAR^SYNTHETIC^TEST`,
  `PatientIdentityRemoved=YES`) e UIDs novos a cada geração.
- Sem `--org-id`, a ingestão usa a organização de desenvolvimento *OCULAR Local Lab*
  (`0c0de000-0000-4000-8000-00000000001a`, criada sob demanda). Os comandos de imagem são
  recusados em staging/produção.
- A saída (stdout) é JSON sem PHI; logs estruturados vão para stderr.
- Códigos de saída do `ingest-dicom`: `0` stored/duplicate · `2` inválido · `4` conflito ·
  `5` storage.

Conflito proposital (mesmo `SOPInstanceUID`, conteúdo diferente):

```bash
docker compose exec gateway sh -c '
  python -m app.cli generate-test-dicom /tmp/tampered.dcm --uids-from /tmp/sample.dcm --pixel-seed 7 &&
  python -m app.cli ingest-dicom /tmp/tampered.dcm'          # DICOM_INSTANCE_CONFLICT, exit 4
```

Pelo host (venv), exporte o ambiente do lab:

```bash
export OCULAR_ENV=development DATABASE_URL=postgresql+asyncpg://ocular:ocular_local_only@127.0.0.1:55432/ocular \
       STORAGE_PROVIDER=s3 S3_ENDPOINT_URL=http://127.0.0.1:59000 S3_FORCE_PATH_STYLE=true \
       S3_BUCKET=ocular-dicom-originals-dev S3_ACCESS_KEY_ID=ocular-gateway-dev \
       S3_SECRET_ACCESS_KEY=ocular_gateway_local_only
python -m app.cli generate-test-dicom sample.dcm
python -m app.cli ingest-dicom sample.dcm
```

Via HTTP (Admin API, JWT do provedor de identidade + membership em `org_members`):
`GET /api/v1/admin/imaging/studies/{study_id}` → Study → Series → Instance → objeto (sem PHI).

## 3. Verificar o objeto no MinIO

```bash
KEY=organizations/<org>/studies/<study>/series/<series>/instances/<instance>/original.dcm
docker compose exec minio sh -c '
  mc alias set lab http://127.0.0.1:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null &&
  mc stat lab/ocular-dicom-originals-dev/'"$KEY"' &&
  mc ls --versions lab/ocular-dicom-originals-dev/'"$KEY"
```

`mc stat` mostra `Checksum: SHA256:<base64>` (calculado pelo servidor) e
`X-Amz-Meta-Sha256: <hex>` — ambos iguais ao `sha256` do banco. O ETag **não** é SHA-256.
Um replay ou conflito não cria nova versão. Console web: <http://127.0.0.1:59001> (usuário
root do `.env`).

## 4. Credencial de connector (dev)

```bash
docker compose exec gateway python -m app.cli create-dev-connector --org-name "Clínica Demo"
```

Token exibido uma única vez; comando recusado em staging/produção.

## 5. Resetar SOMENTE o ambiente local

```bash
docker compose down -v        # remove containers + volumes pgdata/miniodata DESTE projeto compose
docker compose up -d --build  # banco recriado só pelas migrations; bucket recriado pelo minio-init
```

`-v` apaga apenas os volumes nomeados do projeto `ocular-gateway` (`pgdata`, `miniodata`). Não
afeta Supabase, Readdy nem outros projetos compose. Para um lab paralelo isolado (ex.: CI ou
outra sessão), use outro nome de projeto e outras portas:

```bash
POSTGRES_HOST_PORT=55442 MINIO_API_HOST_PORT=59010 MINIO_CONSOLE_HOST_PORT=59011 \
GATEWAY_HOST_PORT=8010 docker compose -p ocular-lab-2 up -d --build
```

## 6. Testes

```bash
docker compose up -d postgres minio minio-init
pytest                       # 328 testes; S3 contra o MinIO (bucket temporário)
REQUIRE_S3_TESTS=1 pytest    # CI: MinIO ausente vira falha em vez de skip
TEST_DATABASE_URL=postgresql+asyncpg://ocular:ocular_local_only@127.0.0.1:55432/outro_db pytest
```

Os testes recriam `ocular_gateway_test` (ou o banco de `TEST_DATABASE_URL`): duas execuções
paralelas precisam de bancos diferentes.

## 7. Segurança do lab

- Portas só em `127.0.0.1`; bucket privado (`mc anonymous set none`), versionado.
- O Gateway usa o usuário MinIO `ocular-gateway-dev` com política restrita ao bucket:
  `GetObject`, `PutObject`, `ListBucket` — **sem delete**. O root do MinIO só é usado pelo
  `minio-init` e por humanos.
- Segredos não aparecem em logs (verificado: 0 ocorrências nos logs dos containers).
- dev/test/prod separados por `OCULAR_ENV`: `STORAGE_PROVIDER=local` é recusado em
  staging/produção; em produção (AWS) as chaves S3 ficam vazias e vale a IAM role da task.
