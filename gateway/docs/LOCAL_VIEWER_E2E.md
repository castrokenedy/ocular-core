# OCULAR — E2E visual local (Viewer)

Roteiro para executar o primeiro E2E visual completo:

```
DICOM sintético → C-STORE → Connector → Gateway → Worker → Study/Series/Instance
→ THUMBNAIL/PREVIEW → Viewer API → frontend (Readdy) → /patients/{id}/imaging
```

Todos os comandos abaixo existem no projeto; rode-os em `gateway/` salvo indicação.
Referências: [LOCAL_LAB.md](LOCAL_LAB.md), [VIEWER_API_CONTRACT.md](VIEWER_API_CONTRACT.md),
[IMAGING_PROCESSING_ARCHITECTURE.md](IMAGING_PROCESSING_ARCHITECTURE.md).

## 0. Estado e pré-requisitos

| Trecho | Estado |
| --- | --- |
| C-STORE → Connector → Gateway → Worker → derivatives → Viewer API → URL assinada | **Pronto**, verificado por `scripts/local_lab_smoke.py` (§3) |
| Frontend chamando o Gateway local (CORS, `VITE_PUBLIC_GATEWAY_URL`) | Pronto por configuração (§2) |
| Login real (Supabase) aceito pelo Gateway local | Configuração por ambiente (§2.3); **valores do projeto a confirmar** |
| Membership do usuário real no banco local | Passo manual explícito (§2.4) |
| **Associação do estudo a um Patient** | **BLOQUEIO** — ver §5 |

Sem a associação ao Patient, o estudo existe (Study/Series/Instance/derivatives acessíveis
por id), mas **não aparece** em `/patients/{id}/timeline` e, portanto, na tela
`/patients/{id}/imaging`.

## 1. Subir e verificar o Local Lab

```bash
cd gateway
docker compose up -d --build
docker compose ps        # postgres, minio, gateway, imaging-worker, connector: healthy
                         # minio-init, migrate, connector-credentials: Exited (0)
curl http://127.0.0.1:8000/health/ready                  # {"status":"ready",...}
curl http://127.0.0.1:18081/health/ready                 # connector
docker compose exec gateway python -m app.cli worker-status   # heartbeat recente
```

## 2. Frontend local ↔ Gateway

### 2.1 URL do Gateway

```
VITE_PUBLIC_GATEWAY_URL=http://127.0.0.1:8000
```

O Gateway só escuta em `127.0.0.1:8000` (`GATEWAY_HOST_PORT`). Use o servidor de
desenvolvimento local do frontend (`npm run dev` na raiz do export do Readdy, porta 3000 em
`vite.config.ts`). A pré-visualização hospedada do Readdy (HTTPS, outra origem) **não** é
suportada por este roteiro.

### 2.2 CORS

Allowlist explícita por ambiente: `CORS_ALLOW_ORIGINS` (lista separada por vírgulas). Padrão do
compose: `http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173`. Outra porta:

```bash
CORS_ALLOW_ORIGINS=http://localhost:4000 docker compose up -d gateway
```

- Métodos `GET, POST, OPTIONS`; cabeçalhos `Authorization`, `Content-Type`,
  `X-Organization-ID`, `X-Request-ID`, `X-Correlation-ID`, `Idempotency-Key` (e `apikey`,
  `x-client-info`, enviados pelo cliente Supabase); `allow_credentials=false` (o token vai no
  `Authorization`, não em cookie).
- `*` é **recusado** na inicialização em staging/produção.
- As imagens vêm de URLs assinadas do MinIO (`http://127.0.0.1:59000/...`): carregue-as com
  `<img src>`; não é preciso CORS para isso.

### 2.3 Autenticação (JWT do Supabase)

O Gateway não tem login: verifica o JWT do usuário (assinatura, `exp`, `iss`, `aud`, `sub`) e
resolve organização e role em `org_members`. Para aceitar o login real do frontend, suba o
gateway com os dados do projeto Supabase e **desligue o segredo HS256 de desenvolvimento**:

```bash
ADMIN_JWT_ISSUER=<iss do access token do Supabase, ex.: https://<projeto>/auth/v1> \
ADMIN_JWT_JWKS_URL=<mesma base>/auth/v1/.well-known/jwks.json \
ADMIN_JWT_ALGORITHMS=ES256,RS256 \
ADMIN_JWT_HS256_SECRET= \
docker compose up -d gateway
```

- `ADMIN_JWT_HS256_SECRET=` vazio **remove** o segredo de desenvolvimento (o compose usa
  `${VAR-default}` exatamente para isso). Não deixe o segredo de dev ativo junto com o issuer
  real.
- O `iss` exato está no próprio access token (claim `iss`).
- A confirmar no projeto do Readdy: o host `*.helloreaddy.com` respondeu **401 "No API key
  found"** ao `/.well-known/jwks.json` sem o cabeçalho `apikey`. O cliente JWKS do Gateway não
  envia `apikey`; se o JWKS só estiver disponível por esse proxy, use a URL direta do projeto
  Supabase. Se o projeto assinar com HS256 legado (sem JWKS), o segredo JWT do projeto **não**
  deve ser copiado para máquinas de desenvolvimento.
- Sem token → 401; sem membership ou role fora de `VIEWER_ALLOWED_ROLES` → 403.

### 2.4 Organização e role (banco do Local Lab)

O Gateway local tem o próprio PostgreSQL: o usuário real precisa de uma linha em
`org_members` **local**, na organização dona dos exames ingeridos pelo connector do lab
(`0c0de000-0000-4000-8000-00000000001a`, *OCULAR Local Lab*). Passo explícito, só no lab:

```bash
docker compose exec -T postgres psql -U ocular -d ocular -v ON_ERROR_STOP=1 \
  -c "INSERT INTO org_members (organization_id, user_id, role)
      VALUES ('0c0de000-0000-4000-8000-00000000001a', '<sub do token>', 'physician')"
```

- Com uma única membership, `X-Organization-ID` é opcional. Se o frontend enviar
  `X-Organization-ID`, ele precisa ser `0c0de000-0000-4000-8000-00000000001a`: outra
  organização → 403.
- `VIEWER_ALLOWED_ROLES` (padrão): `owner, admin, member, physician, clinician, doctor,
  technician`.

## 3. Smoke test do backend (sem frontend)

```bash
cd gateway
python scripts/local_lab_smoke.py            # Python 3.11+, só biblioteca padrão + docker
```

Gera um DICOM sintético **dentro** do container do connector (`generate-test-dicom`), envia
por C-ECHO + C-STORE (`send-dicom`), espera o processamento, emite um JWT de desenvolvimento
(`create-dev-viewer-token --role physician`) e verifica, pela Viewer API real:

- `STORED → PROCESSING → READY/WARNING`, `thumbnail_derivative_id` e `preview_derivative_id`;
- `source_sha256` de cada derivative = SHA-256 do original;
- `/derivatives/{id}/access` → GET na URL assinada: 200, `image/webp`, WebP válido, SHA-256
  igual ao registrado; o mesmo objeto sem assinatura → 403 (bucket privado);
- `original.dcm` existe e mantém o SHA-256 (`show-study --verify-storage`).

Saída: JSON sem PHI, sem token e sem URL assinada (só host e `expires_at`). Exit code 0/1.
Cada execução acrescenta um usuário de desenvolvimento a `org_members` do lab.

## 4. Roteiro do E2E visual

No Git Bash (Windows), exporte `MSYS_NO_PATHCONV=1` antes dos comandos com `/tmp/...`, senão o
caminho é convertido para `C:/...` e o container recusa.

| # | Passo | Comando / verificação |
| --- | --- | --- |
| 1 | Iniciar o Local Lab | `docker compose up -d --build` |
| 2 | Verificar health | §1 |
| 3 | Iniciar o frontend local | `npm install && npm run dev` (raiz do export do Readdy) → `http://localhost:3000` |
| 4 | Configurar `VITE_PUBLIC_GATEWAY_URL` | `.env` do frontend: `VITE_PUBLIC_GATEWAY_URL=http://127.0.0.1:8000`; reiniciar o `npm run dev` |
| 5 | Autenticar | login normal (Supabase); gateway configurado como §2.3 |
| 6 | Organização | membership local (§2.4); com mais de uma, o frontend envia `X-Organization-ID` |
| 7 | Enviar DICOM via C-STORE | `docker compose exec connector python -m ocular_connector generate-test-dicom /tmp/e2e.dcm --frames 5` e `docker compose exec connector python -m ocular_connector send-dicom /tmp/e2e.dcm --host 127.0.0.1 --port 11112 --called-aet OCULAR_CONNECTOR --calling-aet OCULAR_SENDER` → `store_statuses: ["0x0000"]` |
| 8 | Connector STORED/SYNCED | `docker compose exec connector python -m ocular_connector status` → item em `SYNCED`, `unsynced_bytes: 0` |
| 9 | Ingestão no Gateway | §6: `imaging.instance.stored` nos logs do gateway; linha em `imaging_instances` |
| 10 | Worker | §6: `imaging.processing.finished` com `status` nos logs do `imaging-worker` |
| 11 | READY | `docker compose exec gateway python -m app.cli show-derivatives <instance_id>` → THUMBNAIL e PREVIEW |
| 12 | Identificar o Patient | **bloqueado** (§5): o estudo fica `UNMATCHED`, `patient_id = null` |
| 13 | Abrir `/patients/{id}/imaging` | depende do passo 12 |
| 14 | Timeline | célula DATA × modalidade (`OCT` para o sintético), status agregado, thumbnail |
| 15 | Abrir Study | `GET /api/v1/imaging/studies/{id}` |
| 16 | Expandir Series | `GET /api/v1/imaging/studies/{id}/series` |
| 17 | Instance | `GET /api/v1/imaging/series/{id}/instances` → `processing_status: READY` |
| 18 | THUMBNAIL | `<img>` vindo de `/derivatives/{thumbnail_derivative_id}/access` |
| 19 | Abrir Viewer | — |
| 20 | PREVIEW | `/derivatives/{preview_derivative_id}/access`; renovar quando `expires_at` passar (5 min) |
| 21 | Zoom/pan/fit/1:1 | sobre o PREVIEW (máx. 1024 px; o sintético é 64×64, nunca ampliado no servidor) |
| 22 | Compare | precisa de dois estudos do mesmo paciente: repetir o passo 7 com outro `--pixel-seed` |
| 23 | Original nunca usado como imagem | DevTools → Network: só requisições `…/derivatives/…/preview.webp` ou `thumbnail.webp`; nenhuma para `original.dcm`; a Viewer API não expõe o original |
| 24 | Sem PHI/token/URL assinada nos logs | §6, último bloco |

## 5. Associação ao Patient — bloqueio atual

- O matching é conservador (`app/domain/patients/matching.py`): `MATCHED` exige um
  identificador confiável (PatientID + issuer) que aponte para **um** paciente sem contradição
  de data de nascimento, sexo ou sobrenome.
- A ingestão usa `no_patient_candidates` (`app/services/dicom_ingestion.py`): não há fonte de
  candidatos no Gateway, então **todo estudo fica `UNMATCHED`** com `patient_id = null`.
- O DICOM sintético usa a identidade fictícia `OCULAR^SYNTHETIC^TEST` / `SYNTHETIC-0001`,
  que não corresponde a nenhum paciente.
- Não existe hoje comando, endpoint nem fluxo para associar manualmente um estudo
  `UNMATCHED` a um Patient. **O E2E visual da tela `/patients/{id}/imaging` está bloqueado
  até existir essa associação.**

**Menor solução segura proposta** (não implementada; depende de aprovação): um comando
explícito de associação manual, auditado, só para estudos `UNMATCHED`:

```
python -m app.cli link-study-patient <study_id> --patient-id <uuid> --org-id <uuid> --reason "<texto>"
```

- só aceita estudo `unmatched` da organização indicada; nunca altera `MATCHED`/`CONFLICT`;
- grava `patient_id`, `status = matched`, `match_result = MANUAL`, e um evento
  `imaging.study.patient_linked` em `event_log` (quem, quando, motivo; sem PHI);
- não toca no DICOM nem nos derivatives; recusado em staging/produção (como os demais
  comandos de dev) até existir a versão Admin API com RBAC e auditoria;
- o `patient_id` é o id do paciente técnico de desenvolvimento cadastrado no frontend.

Não adotado: `UPDATE imaging_studies SET patient_id = ...` direto no banco (sem auditoria),
nem candidatos automáticos por nome, data de nascimento ou PatientID sintético.

## 6. Observabilidade durante o teste

Logs JSON, sem PHI; em outro terminal:

```bash
docker compose logs -f connector gateway imaging-worker | grep -v '/health'
```

| Etapa | Log (`docker compose logs`) | `event_log` (banco) |
| --- | --- | --- |
| C-STORE recebido | connector: `dicom.association.accepted`, `dicom.echo` | — |
| Spool persistido | connector: `dicom.store.stored` (`item_id`, `size_bytes`), emitido só após fsync + SQLite | — |
| Upload realizado | connector: `sync.item.synced` (`item_id`, `duplicated`) | — |
| Instance criada | gateway: `imaging.ingest.received`, `imaging.instance.stored` | `imaging.study.created`, `imaging.series.created`, `imaging.instance.stored` |
| Job criado | — | `processing.job.created` |
| Worker claim | — | `processing_jobs`: `status = running`, `worker_id`, `lease_expires_at`; `imaging.processing.started` |
| Render | imaging-worker: `imaging.processing.finished` (`status`, `classification`, `derivatives_created`) | — |
| Derivative criado | — | `imaging.derivative.created` (1 por derivative) |
| READY | — | `imaging.processing.completed` (ou `.warning` / `.failed` / `.unsupported`) |

```bash
docker compose exec -T postgres psql -U ocular -d ocular -c \
  "SELECT type, status, attempts, worker_id, lease_expires_at, last_error_code
     FROM processing_jobs ORDER BY created_at DESC LIMIT 5"
docker compose exec -T postgres psql -U ocular -d ocular -c \
  "SELECT event_type, aggregate_id, occurred_at FROM event_log
    WHERE event_type LIKE 'imaging.%' ORDER BY occurred_at DESC LIMIT 10"
```

Verificação de vazamento (deve imprimir 0):

```bash
docker compose logs connector gateway imaging-worker 2>&1 \
  | grep -ciE 'X-Amz-Signature|Bearer |SYNTHETIC\^TEST|SYNTHETIC-0001|19000101'
```
