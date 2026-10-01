# OCULAR Connector v0.1

Agente **on-premises** instalado na rede local (LAN) da clínica. Recebe exames dos
equipamentos por **DICOM DIMSE (C-ECHO / C-STORE)**, grava os bytes recebidos num **spool
local durável** (arquivos + SQLite) e os sincroniza depois com o **Ocular Gateway** por
HTTPS, sempre por conexão de saída.

> **Regra fundamental:** um C-STORE só recebe `Success (0x0000)` depois que o arquivo está
> em disco (`fsync` + rename atômico) e o estado está commitado no SQLite. O ACK **não
> depende da internet**. Se a nuvem cair depois do ACK, o exame continua no spool e é
> enviado quando ela voltar.

| Documento | Conteúdo |
| --- | --- |
| [docs/CONNECTOR_ARCHITECTURE.md](docs/CONNECTOR_ARCHITECTURE.md) | componentes, AE Title/porta/firewall, spool, SQLite, protocolo com o Gateway, segurança, preservação do original |
| [docs/CONNECTOR_OFFLINE_RESILIENCE.md](docs/CONNECTOR_OFFLINE_RESILIENCE.md) | durabilidade antes do ACK, estados, recuperação após crash, retry/backoff, quarentena, retenção, health |

```
Equipamento ──C-STORE (LAN)──▶ Connector ──HTTPS (saída)──▶ Gateway ──▶ PostgreSQL + MinIO/S3
                               │ pynetdicom SCP
                               │ spool/{uuid}/original.dcm  (fsync + rename)
                               │ state/connector.sqlite3    (WAL, synchronous=FULL)
                               │ sync worker (backoff + jitter)
                               └ /health/live · /health/ready  (local)
```

## Rodar no Local Lab

```bash
cd gateway
docker compose up -d --build     # postgres, minio, gateway, connector (+ bootstrap dev)
curl http://127.0.0.1:18081/health/ready

python -m ocular_connector generate-test-dicom sample.dcm
python -m ocular_connector send-dicom sample.dcm --host 127.0.0.1 --port 11112 \
       --called-aet OCULAR_CONNECTOR --calling-aet OCULAR_SENDER    # C-ECHO + C-STORE
docker compose exec connector python -m ocular_connector status      # spool (sem PHI)
```

Demonstração offline: `docker compose stop gateway` → envie → `status` mostra o item
pendente → `docker compose restart connector` → `docker compose start gateway` → o item
vira `SYNCED` sozinho.

## Desenvolvimento

```bash
cd connector
pip install -e ".[dev]"
pytest                                   # DIMSE, spool, recuperação, sync (Gateway simulado)
REQUIRE_E2E=1 pytest tests/test_offline_e2e.py   # Gateway real + PostgreSQL + MinIO
OCULAR_LAB_E2E=1 pytest tests/test_lab_docker.py # containers reais (projeto compose isolado)
ruff check . && ruff format --check . && mypy
```

## Configuração (variáveis de ambiente)

| Variável | Padrão | Observação |
| --- | --- | --- |
| `OCULAR_ENV` | `production` | `development`/`test` liberam HTTP e política de AE aberta |
| `CONNECTOR_AE_TITLE` | `OCULAR_CONNECTOR` | Called AE Title exigido |
| `CONNECTOR_DICOM_HOST` / `CONNECTOR_DICOM_PORT` | `0.0.0.0` / `11112` | só na LAN; nunca expor na internet |
| `CONNECTOR_ALLOWED_CALLING_AETS` | vazio | lista CSV; **obrigatória** em produção (ou `CONNECTOR_ALLOW_ANY_CALLING_AE=true`, explícito) |
| `CONNECTOR_MAX_ASSOCIATIONS` | `32` | associações simultâneas |
| `CONNECTOR_DATA_DIR` | `/var/lib/ocular-connector` | `spool/`, `quarantine/`, `state/` — volume persistente |
| `CONNECTOR_MIN_FREE_DISK_BYTES` | 1 GiB | abaixo disso, C-STORE → `0xA700` e `/health/ready` 503 |
| `CONNECTOR_MAX_INSTANCE_BYTES` | 1 GiB | limite por instância |
| `CONNECTOR_RETENTION_DAYS` | vazio (guarda para sempre) | só apaga `SYNCED` mais antigos que isso |
| `CONNECTOR_GATEWAY_URL` | `http://127.0.0.1:8000` | **HTTPS obrigatório** em staging/produção |
| `CONNECTOR_TOKEN_FILE` / `CONNECTOR_TOKEN` | — | token `oc_live_…`; o arquivo (secret) tem precedência e é relido a cada uso; nunca vai para o SQLite nem para logs |
| `CONNECTOR_GATEWAY_CA_BUNDLE` | — | CA privada; **não existe** opção para desligar a verificação TLS |
| `CONNECTOR_SYNC_BACKOFF_BASE_SECONDS` / `_MAX_SECONDS` | `2` / `300` | backoff exponencial com jitter |
| `CONNECTOR_SYNC_MAX_ATTEMPTS` | `0` (ilimitado) | >0: esgotado → quarentena (nunca apaga) |
| `CONNECTOR_HEALTH_HOST` / `_PORT` | `127.0.0.1` / `8081` | health local |

## Comandos

```
python -m ocular_connector run | status | generate-test-dicom FILE
python -m ocular_connector echo --host H --port P --called-aet AET
python -m ocular_connector send-dicom FILE... --host H --port P --called-aet AET [--calling-aet AET]
```

**Fora do escopo:** Modality Worklist, DICOMweb, C-FIND/C-MOVE/C-GET, viewer, thumbnails,
IA, auto-update.
