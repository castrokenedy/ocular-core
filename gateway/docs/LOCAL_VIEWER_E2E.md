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
| C-STORE → Connector → Gateway → Worker → derivatives → Viewer API → URL assinada | **Pronto** (`scripts/local_lab_smoke.py`, §3) |
| Associação manual do estudo ao paciente técnico → timeline | **Pronto** (§5.2); dois estudos no mesmo paciente para Compare verificados pela API |
| Gateway acessível pelo browser (URL, CORS) | **Pronto** para `http://localhost:3000` e `http://127.0.0.1:3000` (§2.2) |
| Login real do frontend (Supabase/Readdy) aceito pelo Gateway | **Pronto** com `ADMIN_AUTH_MODE=remote` (§2.3, [IDENTITY_ARCHITECTURE.md](IDENTITY_ARCHITECTURE.md)) |
| Frontend com a integração do Viewer | export do Readdy com `VITE_PUBLIC_GATEWAY_URL` (o `src/` deste repositório, de 29/09, ainda não o usa) |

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

### 2.1 URL do Gateway e origem do frontend

```
VITE_PUBLIC_GATEWAY_URL=http://127.0.0.1:8000
```

- O Gateway só escuta em `127.0.0.1:8000` (`GATEWAY_HOST_PORT`).
- `npm run dev` (Vite) usa a porta **3000** (`vite.config.ts`, `server.port`). Sem
  `strictPort`, se 3000 estiver ocupada o Vite sobe em 3001: confira a URL que ele imprime.
  `npm run preview` usa outra porta (4173).
- Abra o frontend por `http://localhost:3000` (ou `http://127.0.0.1:3000`). O endereço de rede
  que o Vite também imprime (`http://<ip-da-máquina>:3000`) **não** está no CORS.
- A pré-visualização hospedada do Readdy (HTTPS, outra origem) **não** é suportada.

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

### 2.3 Autenticação do login real (`ADMIN_AUTH_MODE=remote`)

O token do provider atual é **HS256, sem `kid` e sem `iss`**: o Gateway não o valida
localmente (isso exigiria copiar o segredo JWT do projeto). No modo `remote`, o próprio
provider confirma o token (`GET <SUPABASE_URL>/auth/v1/user`); o Gateway extrai só o `sub`, e
organização e role vêm de `org_members` local. Detalhes, garantias e falhas em
[IDENTITY_ARCHITECTURE.md](IDENTITY_ARCHITECTURE.md).

Configuração **local**, num arquivo ignorado pelo Git (`gateway/.env`, lido pelo
`docker compose`). Nunca no repositório, nunca em documentação:

```bash
# gateway/.env  (git-ignored)
ADMIN_AUTH_MODE=remote
ADMIN_REMOTE_AUTH_URL=<VITE_PUBLIC_SUPABASE_URL sem barra final>/auth/v1/user
ADMIN_REMOTE_AUTH_APIKEY=<o mesmo valor de VITE_PUBLIC_SUPABASE_ANON_KEY do frontend>
```

```bash
docker compose up -d --build gateway     # recria o gateway com o código e o modo novos
docker compose logs gateway | grep -c remote_auth.success   # após o primeiro acesso do browser
```

- `APIKEY` é a chave **pública** (anon) que o frontend já publica. **Nunca** use a
  service-role key, o segredo JWT ou senha de banco.
- `ADMIN_JWT_AUDIENCE` fica no padrão `authenticated` (o `aud` do token real).
- O modo é explícito: com `remote`, o JWT de desenvolvimento (`create-dev-viewer-token`) **não**
  é aceito. Para voltar ao token de desenvolvimento, remova `ADMIN_AUTH_MODE=remote` (o padrão é
  `jwks`).
- Sem token → 401. Provider fora do ar, token recusado ou expirado → 401 (falha fechada). Sem
  membership local → 403.

### 2.4 Organização e role (banco do Local Lab)

A autoridade de organização e role é o `org_members` do **PostgreSQL OCULAR**. O usuário
autenticado precisa de uma membership local, na organização dona dos exames ingeridos pelo
connector do lab (`0c0de000-0000-4000-8000-00000000001a`, *OCULAR Local Lab*):

```bash
docker compose exec gateway python -m app.cli create-dev-membership \
  --user-id <sub do token> --org-id 0c0de000-0000-4000-8000-00000000001a --role physician
# → {"status": "created", ...}   (de novo: "exists"; role diferente: "conflict_other_role", exit 4)
```

- `sub`: obtido no DevTools do navegador com o procedimento do §2.5, sem imprimir o token.
- Com uma única membership, **nenhum** `X-Organization-ID` é necessário. O frontend não o
  envia mais, e o Gateway usa a membership local.
- `create-dev-membership` é recusado em staging/produção.
- `VIEWER_ALLOWED_ROLES` (padrão): `owner, admin, member, physician, clinician, doctor,
  technician`.

### 2.5 Ler `sub`/`alg`/`aud` do token sem expô-lo

Com o frontend logado em `http://localhost:3000`, no Console do DevTools (se o Chrome pedir,
digite `allow pasting` antes):

```js
(() => {
  const s = JSON.parse(localStorage.getItem("ocular-auth") || "null");
  const t = s && s.access_token;
  if (!t) return "sem sessão";
  const dec = (p) => JSON.parse(atob(p.replace(/-/g, "+").replace(/_/g, "/") + "=".repeat((4 - (p.length % 4)) % 4)));
  const [h, c] = t.split(".").slice(0, 2).map(dec);
  return { alg: h.alg, kid: h.kid ?? null, iss: c.iss, aud: c.aud, sub: c.sub, exp: new Date(c.exp * 1000).toISOString() };
})()
```

Mostra só esses campos; não grava nem envia nada. Não copie o token para arquivos ou relatórios.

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
O smoke usa o JWT de desenvolvimento: rode-o com o Gateway no modo padrão (`jwks`). No modo
`remote` (§2.3), o token de desenvolvimento é recusado por desenho.
Cada execução acrescenta ao banco do lab um usuário de desenvolvimento (`org_members`) e um
paciente técnico fictício (`patients`).

## 4. Roteiro do E2E visual (comandos reais)

Rode em `gateway/`. No Git Bash (Windows), exporte antes `MSYS_NO_PATHCONV=1`; sem isso,
`/tmp/...` vira `C:/...` e o container recusa.

**A. Verificar serviços** (não reconstrua se tudo estiver `healthy`):

```bash
docker compose ps
curl -s http://127.0.0.1:8000/health/ready ; curl -s http://127.0.0.1:18081/health/ready
docker compose exec gateway python -m app.cli worker-status
```

Com o disco do Docker lento, `/health/ready` pode responder 503 por alguns segundos (timeout
do banco de 2 s). Repita antes de concluir que há falha.

**B. Iniciar o frontend** (raiz do export do Readdy que contém a integração do Viewer):
`npm install && npm run dev` → `http://localhost:3000`.

**C. `VITE_PUBLIC_GATEWAY_URL`:** no `.env` do frontend,
`VITE_PUBLIC_GATEWAY_URL=http://127.0.0.1:8000`; reinicie o `npm run dev`.

**D. Autenticar:** configure o Gateway no modo `remote` (§2.3) e faça o login normal no
frontend.

**E. Membership local:** `sub` pelo §2.5 e `create-dev-membership` (§2.4).

**F. Paciente técnico:** crie no frontend um paciente **fictício** (nome, por exemplo,
"PACIENTE TÉCNICO E2E"; nunca um paciente real) e copie o `id` da URL dele. Depois espelhe-o
no banco do lab com o **mesmo** id:

```bash
docker compose exec gateway python -m app.cli create-dev-patient --patient-id <patient_id>
```

**G + H. Gerar e enviar dois exames** (dois `StudyInstanceUID` distintos, para o Compare):

```bash
docker compose exec connector python -m ocular_connector generate-test-dicom /tmp/e2e-1.dcm --frames 5 --pixel-seed 4101
docker compose exec connector python -m ocular_connector send-dicom /tmp/e2e-1.dcm \
  --host 127.0.0.1 --port 11112 --called-aet OCULAR_CONNECTOR --calling-aet OCULAR_SENDER
docker compose exec connector python -m ocular_connector generate-test-dicom /tmp/e2e-2.dcm --frames 3 --pixel-seed 4202
docker compose exec connector python -m ocular_connector send-dicom /tmp/e2e-2.dcm \
  --host 127.0.0.1 --port 11112 --called-aet OCULAR_CONNECTOR --calling-aet OCULAR_SENDER
```

Anote o `sop_instance_uid` impresso por cada `generate-test-dicom`. Esperado:
`"store_statuses": ["0x0000"]`.

**I/J/K. Observar** (outro terminal; detalhes no §6):

```bash
docker compose exec connector python -m ocular_connector status      # SYNCED, unsynced_bytes 0
docker compose logs -f connector gateway imaging-worker | grep -v '/health'
```

**L. `study_id` e estado de cada exame:**

```bash
docker compose exec -T postgres psql -U ocular -d ocular -tA -v uid=<sop_instance_uid> <<'SQL'
SELECT study_id, id AS instance_id, processing_status FROM imaging_instances WHERE sop_instance_uid = :'uid';
SQL
```

**M. Associação manual explícita** (uma vez por estudo):

```bash
docker compose exec gateway python -m app.cli link-study-patient <study_id> \
  --patient-id <patient_id> --reason "local-visual-e2e (manual link)" --actor <seu-nome>
```

**N. Timeline pela API** (token de desenvolvimento só para conferir o backend; o frontend usa o
login real):

```bash
TOKEN=$(docker compose exec -T gateway python -m app.cli create-dev-viewer-token --role physician --hours 1 \
  | python -c "import json,sys; print(json.load(sys.stdin)['token'])")
curl -s -H "Authorization: Bearer $TOKEN" \
  http://127.0.0.1:8000/api/v1/imaging/patients/<patient_id>/timeline \
  | python -c "import json,sys; print(len({i['study_id'] for i in json.load(sys.stdin)['items']}))"   # 2
unset TOKEN
```

**O. Abrir** `http://localhost:3000/patients/<patient_id>/imaging`.

Limitação do gerador: todo exame sintético tem `StudyDate = 2026-01-01` e lateralidade `R`
(→ `OD`). Os dois estudos ficam, portanto, na **mesma data** da timeline (entradas distintas
por `study_id`). Datas diferentes exigiriam mudar o gerador, fora do escopo desta sprint.

### 4.1 Checklist visual

- [ ] Patient Workspace abre
- [ ] Timeline contém exame recebido
- [ ] data correta (2026-01-01 para o sintético)
- [ ] modalidade correta (`OCT`)
- [ ] laterality correta (`OD`) ou `UNKNOWN` honesto
- [ ] Study Browser abre estudo
- [ ] Series Browser abre série
- [ ] Instance aparece
- [ ] THUMBNAIL aparece
- [ ] Viewer abre PREVIEW
- [ ] imagem é WebP derivative
- [ ] `original.dcm` NÃO foi usado pelo browser
- [ ] zoom funciona
- [ ] pan funciona
- [ ] reset funciona
- [ ] fit funciona
- [ ] 1:1 funciona
- [ ] fullscreen funciona
- [ ] Compare permite seleção válida
- [ ] Compare abre previews independentes
- [ ] OD/OS não é inferido
- [ ] signed URL renova conforme necessário (após 5 min, novo `/access`)
- [ ] nenhum erro 401 inesperado
- [ ] nenhum erro 403 inesperado
- [ ] nenhum erro CORS
- [ ] nenhum token aparece em log
- [ ] nenhuma signed URL aparece em log
- [ ] nenhuma PHI real aparece em log

### 4.2 DevTools → Network

| Chamada | Status | `Authorization` | `X-Organization-ID` | `Content-Type` da resposta |
| --- | --- | --- | --- | --- |
| `GET /api/v1/imaging/patients/{id}/timeline` | 200 | `Bearer …` presente | só se o usuário tiver mais de uma organização | `application/json` |
| `GET /api/v1/imaging/studies/{id}` | 200 | presente | idem | `application/json` |
| `GET /api/v1/imaging/studies/{id}/series` | 200 | presente | idem | `application/json` |
| `GET /api/v1/imaging/series/{id}/instances` | 200 | presente | idem | `application/json` |
| `GET /api/v1/imaging/instances/{id}` e `/derivatives` | 200 | presente | idem | `application/json` |
| `GET /api/v1/imaging/derivatives/{id}/access` | 200 | presente | idem | `application/json` |
| `GET http://127.0.0.1:59000/…/thumbnail.webp` / `preview.webp` (URL assinada) | 200 | **ausente** (a assinatura vai na query) | ausente | `image/webp` |

- Um `OPTIONS` (preflight) por rota da API, com 200 e `access-control-allow-origin` igual à
  origem do frontend.
- Filtro `original.dcm` no Network: **nenhuma** requisição.
- Não copie tokens nem URLs assinadas para relatórios ou capturas de tela.

### 4.3 Transição PROCESSING → READY

Abra a tela do paciente **antes** de enviar o exame (passos G–H) e faça o link logo que a
instância aparecer. O esperado é ver `PROCESSING` e, sem recarregar a página, `READY` com
thumbnail e preview (revalidação do frontend, contrato §4a). O processamento do sintético leva
poucos segundos, então a observação pode não ser confiável. Nenhum atraso artificial foi
introduzido no backend.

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
