# READDY → PYTHON VIEWER API — IMAGING MIGRATION STATUS

**Sprint 04E-C — Frontend Closure / Viewer Contract Alignment.**
Estado real da migração do frontend Readdy para o **Ocular Python Viewer API**.
Autoridade do contrato: `gateway/docs/VIEWER_API_CONTRACT.md` (v1 / revisão 04E-C).
Implementação de referência: `gateway/app/api/routes/viewer.py`.

> Regra desta sprint: **não inventar** endpoints/DTOs/enums/status/paginação/auth.
> Onde o contrato não especifica algo, o comportamento é deixado **explícito como débito** —
> nunca presumido em silêncio.

**Status:** integração frontend 04E completa · **E2E local pendente de execução**
(não há ambiente Local Lab acessível a partir do Readdy — ver §22).

---

## 1. Arquitetura alvo

```
Readdy UI (Clinical Imaging Workspace)
        ↓  services (viewer.service, imagingTimeline.service, imaging.service)
ocularApi.client  →  HTTPS + JWT (Bearer) + X-Organization-ID
        ↓
OCULAR Python Viewer API   (/api/v1/imaging/...)
        ↓
PostgreSQL + Object Storage (derivatives WebP; DICOM original imutável)
```

O transporte é escolhido **uma única vez** em `hooks/useImagingSource.ts`:
- `VITE_PUBLIC_GATEWAY_URL` configurado → **Python Viewer API** (primário). Sem fallback silencioso.
- Não configurado → **Readdy Backend** (fallback legado, intacto).

Os componentes React **não** sabem qual transporte está ativo.

---

## 2. Auditoria das chamadas de imaging (classificação)

| Chamada / arquivo | Classificação | Observação |
|---|---|---|
| `services/ocularApi.client.ts` | **PYTHON_API** | client central do Viewer API |
| `services/ocularViewerApi.service.ts` | **PYTHON_API** | endpoints `/api/v1/imaging/*` |
| `services/derivativeAccess.service.ts` | **PYTHON_API** | signed URL + cache/renovação |
| `hooks/useOcularImaging.ts` | **PYTHON_API** | timeline/cursor + lazy series/instances + **revalidação** |
| `hooks/useImagingSource.ts` | **PYTHON_API + READDY_BACKEND** | seletor de transporte (sem fallback em erro) |
| `hooks/useDerivativeUrl.ts` | **PYTHON_API** | signed URL reativa |
| `services/viewer.service.ts` | **PYTHON_API (adaptado) + READDY_BACKEND** | datasets; carrega derivative ids e processing status |
| `services/imagingTimeline.service.ts` | **READDY_BACKEND (LEGACY)** | usada só no fallback; mantida |
| `services/imaging.service.ts` | **READDY_BACKEND (LEGACY)** | studies/series/instances; outras telas ainda usam |
| `services/images.service.ts` | **READDY_BACKEND (LEGACY)** | `exam_images` (uploads); mantido |
| `lib/gateway.ts` / `services/gatewayApi.service.ts` | **READDY_BACKEND (LEGACY/M2M)** | adapter do Connector API; **não** é o Viewer API |

Nada foi removido: `imaging.service`, `imagingTimeline.service` e `images.service`
continuam atendendo galerias, exames, uploads e o Work Queue.

---

## 3. Endpoints utilizados (exatamente os do contrato)

| Método e path | Uso no frontend |
|---|---|
| `GET /api/v1/imaging/patients/{patient_id}/timeline` | timeline DATA × MODALIDADE (cursor, limit ≤ 200) |
| `GET /api/v1/imaging/studies/{study_id}` | enriquecer Study no browser |
| `GET /api/v1/imaging/studies/{study_id}/series` | séries do estudo (lazy) |
| `GET /api/v1/imaging/series/{series_id}/instances` | instâncias (lazy) |
| `GET /api/v1/imaging/instances/{instance_id}` | detalhe da instância (derivatives/FrameManifest) — disponível no service |
| `GET /api/v1/imaging/instances/{instance_id}/derivatives` | todas as versões (envelope `{ instance_id, items }` — ver §4) |
| `GET /api/v1/imaging/derivatives/{derivative_id}/access` | **signed URL** temporária |

---

## 4. Envelope do endpoint de derivatives (04E-C — confirmado no Local Lab)

- Resposta REAL do backend (`GET /api/v1/imaging/instances/{instance_id}/derivatives`):

  ```json
  { "instance_id": "<uuid>", "items": [ <DerivativeSummary> ] }
  ```

- **Não é paginado**: não existe `next_cursor` nem `limit`.
- Tipo do envelope: `ApiInstanceDerivativesResponse { instance_id; items }`.
- `listInstanceDerivatives` retorna `ApiInstanceDerivativesResponse`; quem precisa do array
  consome `response.items`. A implementação antiga que tratava a resposta inteira como
  `ApiDerivativeSummary[]` foi **removida**.

## 5. DTO do derivative

`ApiDerivativeSummary` (contrato 04E-C): `id`, `derivative_type`, `mime_type`, `width`,
`height`, `frame_index`, `size_bytes`, `derivative_sha256`, `source_sha256`, `pipeline_name`,
`pipeline_version`, `renderer_version`, `is_current`, `created_at`.

- **O item NÃO contém `instance_id`.** O `instance_id` vem do envelope
  (`ApiInstanceDerivativesResponse.instance_id`) ou do `InstanceDetail`. Não é inventado por derivative.
- `width`, `height`, `frame_index` e `size_bytes` podem ser `null`.
- Usar sempre as de `is_current: true`.

---

## 6. Autenticação

- `Authorization: Bearer <JWT Supabase Auth>` obtido via sessão existente
  (`supabase.auth.getSession()`), **sem** cópia extra, sem persistência, sem URL/query/localStorage.
- Sem token local → `UNAUTHENTICATED` tratado antes da request.

## 7. Organization context

- `X-Organization-ID` é enviado **somente** quando o usuário pertence a mais de uma
  organização (checagem em `org_members`). Com 0–1 membership, o backend resolve sozinho.
- A organização **nunca** é tratada como autorização no frontend: o backend é autoridade.

## 8. Roles — `physician` (RBAC)

- O contrato usa `VIEWER_ALLOWED_ROLES` com padrão `owner, admin, member, clinician, doctor, technician`.
- **Valor real em `org_members.role` deste projeto: `physician`.**
- **O frontend NÃO implementa autorização paralela.** Ele apenas envia o JWT da sessão;
  **não bloqueia** `physician` localmente e **não** reescreve `physician → doctor/clinician`.
- A decisão de permitir `physician` é do **backend Python** (`VIEWER_ALLOWED_ROLES`).
  Enquanto não incluído, o Viewer API tende a responder **403 `FORBIDDEN`** — comportamento
  exibido honestamente como erro, sem fallback silencioso.

---

## 9. Timeline

- Matriz **DATA × MODALIDADE CLÍNICA** preservada. Colunas = `clinical_modality` do backend;
  `UNKNOWN` aparece em **coluna própria**.
- Campos reais consumidos: `study_date`, `study_time`, `study_description`, `clinical_modality`,
  `dicom_modalities`, `laterality`/`lateralities`, `devices[]`, `processing_status`,
  `series_ids`, `series_count`, `instance_count`, `thumbnail_derivative_id`, `has_thumbnail`.
- **Nenhuma renormalização de modalidade no frontend** para o path Python: `UNKNOWN` permanece `UNKNOWN`.
- Premissa backend **OP → FUNDUS** (pode incluir imagens externas/segmento anterior):
  o frontend **não corrige** — apenas consome a classificação atual.

### Paginação por cursor
- `next_cursor` opaco; `?cursor=` para continuar; `null` = fim.
- Botão "Carregar mais exames" na timeline; itens são **deduplicados por id** ao acumular.
- **Dívida backend conhecida e documentada:** filtros da timeline são aplicados às entradas de
  cada página de estudos; uma página pode vir com menos itens que `limit` (ou vazia) com
  `next_cursor` não nulo. O frontend **não** compensa isso com lógica enganosa — apenas
  continua até `next_cursor = null`.

---

## 10. Study / Series / Instance Browser

- Browser migrado para o Viewer API **preservando a interface** atual.
- **Lazy loading real:** séries carregadas ao expandir o estudo; instâncias ao
  expandir/renderizar a série. Não carrega todas as instâncias de uma vez.
- Só metadata disponível é exibida. Device vem de `devices[]` (manufacturer/model), não de `device_id`.

---

## 11. Derivatives / Thumbnail / Preview / Signed URL

- **THUMBNAIL** → `DerivativeThumb` no Study/Series Browser (lazy via IntersectionObserver).
- **PREVIEW** → Viewport principal e Compare.
- **Nunca** o `original.dcm` como imagem: o path Python só expõe **derivatives** via `/access`.
- Signed URL obtida em `GET /derivatives/{id}/access`; usada direto em `<img src>`.
- **Derivative ID é a identidade; signed URL nunca é identidade.** Cache **em memória** por
  `derivative_id`, respeitando `expires_at` (TTL ~300s); **nunca** persistida/logada.
- Renovação automática **antes** de expirar (janela de 30s) + **uma** tentativa controlada se
  o `<img>` falhar (sem loop). Cada viewport do Compare é independente.

### Modelo canônico de derivatives (§6 do sprint)
- **Novo Viewer / Compare / DerivativeThumb** usam exclusivamente os derivatives da
  **Viewer API** (`imaging_derivatives` no pipeline Python).
- `image_derivatives` (tabela do frontend, com `type/url` próprios) permanece **isolada** para
  telas legadas. **Sem migração destrutiva** nesta sprint. Fronteira documentada aqui.

---

## 12. Lifecycle de processamento, frame representativo e multiframe

- Vocabulário exato do contrato: `RECEIVED · STORED · PROCESSING · READY · WARNING · FAILED · UNSUPPORTED`.
- UI: `PROCESSING` → indicador + polling moderado; `READY` → carrega derivative;
  `WARNING` → exibe com ressalva técnica (não bloqueia a imagem e não é interpretação clínica);
  `FAILED` → indisponibilidade, com "Atualizar" para reconsultar o status;
  `UNSUPPORTED` → "visualização ainda não disponível para este formato" (original permanece; metadata segue visível).
- **Frame representativo:** exibido como "Frame representativo (n/i)" do `frame_manifest` —
  **não** é resumo clínico do volume.
- **Multiframe:** apenas o frame representativo; sem slider/navegação de volume nesta sprint.

---

## 13. Revalidação PROCESSING → READY (04E-C) — correção do stale state

> Corrige a dívida da 04E-B: "uma série/instância previamente carregada podia continuar com
> `preview_derivative_id = null` mesmo depois da timeline virar READY".

`hooks/useOcularImaging.ts` agora:
1. Mantém o **último `ProcessingStatus` conhecido por estudo** (`statusByStudyRef`).
2. No polling, ao detectar a transição **de estado pendente (`RECEIVED/STORED/PROCESSING`)
   para estado terminal (`READY/WARNING/FAILED/UNSUPPORTED`)**, chama `revalidateStudy`.
3. `revalidateStudy` **re-lê** (force) `Study + Series` e **re-lê as instâncias** das séries
   já carregadas — obtendo `thumbnail_derivative_id`/`preview_derivative_id` que passaram a existir.
4. **Sem reload de página.** Thumbnail e PREVIEW aparecem automaticamente quando o derivado existe.
5. Aplica-se também aos estudos do **Compare** (os datasets vêm dos mesmos `instances`).

**Stale-state protection (§11):** request identity (generation guard) por Study e por Series +
guarda de paciente. Uma resposta atrasada de **Study A** é descartada e **não** sobrescreve a
seleção atual (**Study B**).

**Correção do merge de polling:** o tick de polling agora usa o modo **"refresh"** (a primeira
página recém-buscada é autoridade — o item novo vence o antigo), preservando as páginas mais
antigas. O modo "append" (paginação) continua sem duplicar.

---

## 14. Polling

- Re-polling **somente** enquanto houver entrada em `RECEIVED/STORED/PROCESSING`.
- Intervalo moderado (15s). Para quando tudo estabiliza (`READY/WARNING/FAILED/UNSUPPORTED`),
  ao desmontar, ou ao trocar de paciente. Sem busy polling.

## 15. Error model, cache e cancellation

- Mapeamento: `400 INVALID_REQUEST`, `401 UNAUTHENTICATED`, `403 FORBIDDEN`,
  `404 NOT_FOUND` (também cross-tenant — não revela existência), `503 DATABASE_UNAVAILABLE`.
- **403 não vira "imagem não encontrada".** Nunca expõe stack trace nem loga JWT/signed URL.
- Cache de **metadata por IDs estáveis**; cache de signed URL só na memória.
- **AbortController** na carga inicial da timeline; request identity em `fetchStudyAndSeries`/`fetchInstances`.

## 16. Performance

thumbnail on demand · preview on demand · cursor pagination · request cancellation ·
sem download de DICOM original · sem eager loading de todas as instâncias ·
sem eager loading de PREVIEW · sem geração massiva de signed URLs.

---

## 17. Chamadas ainda dependentes do Readdy (fallback / outras telas)

- `services/imaging.service.ts` — Studies/Series/Instances (legado).
- `services/imagingTimeline.service.ts` — timeline (legado).
- `services/images.service.ts` — `exam_images` (uploads, galeria).
- `lib/gateway.ts` + `services/gatewayApi.service.ts` — adapter M2M do Connector (não é Viewer API).
- Usadas por: galerias, abas de exames do paciente, uploads, Work Queue, Unmatched Studies.

---

## 18. Limitação ambiental (não falsificar sucesso)

- **Não há ambiente acessível** do Local Lab a partir do Readdy.
- **Não** foi executado o teste ponta-a-ponta real
  (C-STORE → Connector → Gateway → Processing Worker → THUMBNAIL/PREVIEW → Viewer).
- Validação feita por **contrato + build**. O sucesso do pipeline real **não** foi simulado.
- Para ativar o path Python: configurar `VITE_PUBLIC_GATEWAY_URL` no ambiente
  (nunca hardcode de host/IP/porta). Sem isso, o workspace usa o fallback Readdy.

---

## 19. Débitos técnicos

1. **Role `physician`** fora de `VIEWER_ALLOWED_ROLES` (ver §8) — depende do backend Python.
2. ~~**Envelope** de `GET /instances/{id}/derivatives`~~ — **resolvido em 04E-C**: envelope real
   `{ instance_id, items }` confirmado no Local Lab (ver §4).
3. **Modelo de derivative divergente:** frontend `image_derivatives`
   (`id, organization_id, instance_id, type, storage_path, mime_type, width, height, created_at`)
   ≠ API `derivatives` (com `derivative_type`, `frame_index`, `is_current`, hashes, pipeline…).
   Convivem; o novo Viewer usa só o modelo da API. Sem migração destrutiva.
4. **Revalidação** cobre Study/Series/Instances já carregados do estudo revalidado. Séries
   adicionais que apareçam depois são obtidas ao expandir. Compare revalida via os mesmos datasets.
5. **Timeline paginada não renderiza em janela virtual** (lista pode ser longa); hoje há
   "Carregar mais" + limite de 24 thumbnails por série.
6. **`X-Organization-ID` multi-org:** o projeto não tem um seletor explícito de organização
   ativa; usamos `current_org_id` como ativa quando há múltiplas memberships.
7. **`laterality` de domínio:** o frontend usa `NA` como sentinela de "não informada";
   `UNKNOWN` da API é convertido **apenas no mapper** (`ocularViewerMappers`). O valor cru
   (incl. `UNKNOWN`) é preservado em `lateralities`. Dívida: unificar o sentinela no domínio.
8. **Sincronização de viewport (Synchronize)** segue sendo apenas **estado de UI** — nenhum
   registro anatômico. Registration é responsabilidade futura do RetiSync.

---

## 20. Divergências frontend × `VIEWER_API_CONTRACT.md` (encontradas)

| Item | Contrato | Projeto/Real | Ação |
|---|---|---|---|
| Roles | `owner, admin, member, clinician, doctor, technician` | `org_members.role = physician` | backend incluir `physician` (frontend não bloqueia) |
| Derivatives | `imaging_derivatives` (API) | `image_derivatives` (frontend, colunas diferentes) | conviver; novo Viewer usa só a API |
| `laterality` | `OD/OS/OU/UNKNOWN` | domínio usa `OD/OS/OU/NA` | conversão isolada no mapper |
| Envelope derivatives endpoint | `{ instance_id, items }` (04E-C) | implementado exatamente assim | resolvido |

---

## 21. Próxima sprint — integração com o Python Gateway

1. Confirmar/ajustar `VIEWER_ALLOWED_ROLES` para incluir `physician`.
2. Confirmar o envelope de `/instances/{id}/derivatives` no Local Lab.
3. Configurar `VITE_PUBLIC_GATEWAY_URL` por ambiente (dev/staging/prod).
4. Executar o **LOCAL E2E VALIDATION** (ver §22).
5. Alinhar `frame_index`/`is_current` no modelo de derivatives do frontend (se passar a persistir localmente).

---

## 22. LOCAL E2E VALIDATION

Passos conceituais para validar o pipeline real (executar quando houver acesso ao Local Lab).
**Não há token real aqui** — use o emitido pelo próprio ambiente.

1. **Subir o Local Lab** (docker compose) com Gateway, PostgreSQL, Object Storage e o Processing Worker.
2. **Subir o frontend local** (dev server do Readdy) apontando para o Gateway acessível.
3. **Configurar `VITE_PUBLIC_GATEWAY_URL`** no ambiente local (a base da API Python, ex. `http://127.0.0.1:8000`;
   nunca commitar host/IP/porta).
4. **Autenticar** um usuário com membership válida em `org_members` (ver §8 — o role precisa
   estar em `VIEWER_ALLOWED_ROLES`). Em Local Lab, `create-dev-viewer-token` (HS256, só dev)
   emite um JWT de desenvolvimento. O frontend envia o token da sessão como `Authorization: Bearer`.
5. **Enviar DICOM via C-STORE** pelo Ocular Connector.
6. **Aguardar o processamento** (Processing Worker → THUMBNAIL/PREVIEW WebP → ImagingDerivative).
7. **Abrir o Patient Imaging Workspace** do paciente.
8. **Confirmar a Timeline** (matriz DATA × MODALIDADE; observar `PROCESSING → READY`).
9. **Abrir o Study** no browser.
10. **Abrir a Series** (séries carregam ao expandir).
11. **Abrir a Instance** (instâncias carregam ao expandir).
12. **Confirmar o THUMBNAIL** (WebP via `/derivatives/{id}/access`), inclusive aparecendo após READY sem reload.
13. **Abrir o Viewer** e confirmar o **PREVIEW** (WebP) via signed URL.
14. **Abrir o Compare** e confirmar 2–4 preivews independentes, cada um com sua signed URL.
15. Confirmar que **nenhum `original.dcm` foi usado** como imagem (apenas derivatives via `/access`).

> Enquanto o Readdy não alcançar o Local Lab, a integração é validada **por contrato + build**;
> a execução ponta-a-ponta fica **pendente** e não é falsificada.