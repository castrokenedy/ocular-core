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
| Associação do estudo a um Patient | **Pronto**: link manual explícito e auditado (§5); matching automático só por identificador único |

Sem associação ao Patient, o estudo existe (Study/Series/Instance/derivatives acessíveis por
id), mas **não aparece** em `/patients/{id}/timeline` nem na tela `/patients/{id}/imaging`. O
DICOM sintético nunca é associado automaticamente (§5.1): o E2E usa o link manual (§5.2).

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
- `original.dcm` existe e mantém o SHA-256 (`show-study --verify-storage`);
- associação **manual** (`create-dev-patient` + `link-study-patient`): a timeline do paciente
  não contém o estudo antes e o contém exatamente uma vez depois; `match_result = MANUAL`;
  nenhum derivative nem processing job novo.

Saída: JSON sem PHI, sem token e sem URL assinada (só host e `expires_at`). Exit code 0/1.
Cada execução acrescenta ao banco do lab um usuário de desenvolvimento (`org_members`) e um
paciente técnico fictício (`patients`).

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
| 12 | Identificar e associar o Patient | `study_id` e link manual: §5.2 (o estudo sintético chega `UNMATCHED`) |
| 13 | Abrir `/patients/{id}/imaging` | `id` = o `--patient-id` usado no link |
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

## 5. Associação ao Patient

### 5.1 Automática (matching conservador, na ingestão) — desligada por padrão

`PATIENT_MATCHING_ENABLED=false` (padrão): **todo estudo novo fica `UNMATCHED`**, mesmo com
`PatientID` idêntico a um prontuário; a associação é só pelo link manual (§5.2). Com `true`:

- Candidatos: pacientes **da mesma organização** cujo `medical_record_number` é **igual** ao
  `PatientID` do DICOM. Busca exata no índice `ix_patients_org_mrn`, lendo no máximo 2
  linhas; sem fuzzy, sem nome, sem descrição, sem fabricante.
- Decisão (`app/domain/patients/matching.py`): 1 candidato sem contradição de data de
  nascimento/sexo → `MATCHED`; 2 ou mais, ou contradição → `CONFLICT`; nenhum → `UNMATCHED`.
  `CONFLICT`/`UNMATCHED` ficam sem `patient_id`.
- DICOM com `IssuerOfPatientID`: `patients` não registra emissor, então não é o mesmo
  identificador → `UNMATCHED`.
- O DICOM sintético tem `IssuerOfPatientID = OCULAR-LOCAL-LAB` e identidade fictícia: **nunca**
  é associado automaticamente.

### 5.2 Manual (explícita e auditada)

Capacidade de domínio: `StudyPatientLinkService.link_study_to_patient`
(`app/services/patient_association.py`). É a única autoridade para associar um estudo a um
paciente. Hoje é usada pelo CLI; uma futura Admin API ou fila de reconciliação deve reutilizá-la.

- Exige organização, estudo, paciente, ator e motivo (1 a 500 caracteres).
- Estudo e paciente precisam ser da mesma organização. Inexistente ou de outra organização
  → `NOT_FOUND`, sem distinção.
- Aceita somente estudo **sem** `patient_id` (`UNMATCHED` ou `CONFLICT`).
- Mesma associação de novo → `already_linked`, sem novo evento (idempotente).
- Estudo já ligado a outro paciente → `PATIENT_LINK_CONFLICT`. Não há reatribuição
  silenciosa; reatribuir será outro fluxo, explícito.
- Grava `patient_id`, `match_result = MANUAL` e `status = matched` (quando era `unmatched`).
  Registra `imaging.study.patient_linked` em `event_log` e em `audit_logs`, com ids, ator,
  motivo, resultado anterior e correlation id, **sem PHI**.
- Não copia o estudo, não move objetos, não reprocessa, não cria job e não altera derivatives
  nem o original.

CLI administrativo local (o mesmo serviço):

```bash
# 1. study_id do exame enviado (sop_instance_uid impresso pelo generate-test-dicom)
docker compose exec -T postgres psql -U ocular -d ocular -tAc   "SELECT study_id FROM imaging_instances WHERE sop_instance_uid = '<sop_instance_uid>'"

# 2. paciente técnico no banco do lab. Com o frontend real, use o MESMO id do paciente
#    que será aberto no frontend (--patient-id); sem ele, um id novo é gerado.
docker compose exec gateway python -m app.cli create-dev-patient [--patient-id <uuid>]

# 3. associação explícita
docker compose exec gateway python -m app.cli link-study-patient <study_id>   --patient-id <patient_id> --reason "local-e2e-validation" [--actor <nome>]
# → {"status": "linked", "match_result": "MANUAL", "previous_match_result": "UNMATCHED", ...}
```

- Códigos de saída: `0` linked/already_linked · `2` inválido · `3` não encontrado ·
  `4` conflito.
- `--org-id` padrão: organização do Local Lab (`0c0de000-0000-4000-8000-00000000001a`).
- `create-dev-patient` é só para o lab: recusado em staging/produção. O cadastro real de
  pacientes pertence ao Clinical Core (OCULAR PostgreSQL), não a este comando.
- `link-study-patient` é recusado em staging/produção, a menos que
  `PATIENT_LINK_CLI_ENABLED=true`. A capacidade de domínio não muda com esse bloqueio.

Verificação:
`GET /api/v1/imaging/patients/<patient_id>/timeline` passa a conter o estudo uma única vez
(`scripts/local_lab_smoke.py` verifica isso).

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
