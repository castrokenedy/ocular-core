# OCULAR — Viewer API Contract (v1.1, Sprint 04E-C)

Contrato para o frontend (Readdy): Patient Imaging Workspace, Longitudinal Timeline, Study/Series
Browser, Viewer Shell e Compare. Implementação: `gateway/app/api/routes/viewer.py`. O OpenAPI
fica em `/openapi.json` quando `EXPOSE_DOCS=true` (Local Lab). Todos os exemplos usam dados
fictícios.

> Os derivatives (thumbnail/preview) são **para visualização**. Eles não substituem o DICOM
> original para interpretação diagnóstica.

**v1.1 (04E-C) — mudanças em relação à v1 (04E-A)**, conferidas contra a implementação
(`app/schemas/viewer.py`) e travadas por teste de contrato (`tests/test_viewer_api.py`):

1. `physician` passa a ser role permitida (§1).
2. Envelope de `GET /instances/{id}/derivatives` explicitado: objeto
   `{"instance_id", "items"}`, não array e sem paginação (§4).
3. `DerivativeSummary` **não tem** `instance_id`: o id da instância está no envelope (§4).
4. `Laterality` sempre presente, nunca `null`: `OD | OS | OU | UNKNOWN` (§3).
5. Ciclo de vida `PROCESSING → READY` e revalidação recomendada (§4a).
6. Exemplo de URL assinada corrigido para o formato real da chave (§4).

## 1. Autenticação e tenant

```
Authorization: Bearer <JWT do provedor de identidade atual (Supabase Auth)>
X-Organization-ID: <uuid>      # somente quando o usuário pertence a várias organizações
```

- O mesmo verificador da Admin API: assinatura (JWKS RS256/ES256), `exp`, `iss`, `aud`.
- A organização vem **apenas** de `org_members` (`user_id = sub`).
- Role precisa estar em `VIEWER_ALLOWED_ROLES` (comparação exata, sem alias). Valor efetivo
  no código (`Settings.viewer_allowed_roles`) e no Local Lab:
  `owner, admin, member, physician, clinician, doctor, technician`. `physician` é o valor real
  de `org_members.role` para médicos. Qualquer outro valor → 403 `FORBIDDEN`. Configurável por
  ambiente (`VIEWER_ALLOWED_ROLES`, lista separada por vírgulas).
- Recurso de outra organização responde **404 `NOT_FOUND`**, idêntico ao de um recurso
  inexistente.
- Sem token → 401 `UNAUTHENTICATED`. Sem membership ou role não permitida → 403 `FORBIDDEN`.
- Local Lab: `docker compose exec gateway python -m app.cli create-dev-viewer-token` emite um
  JWT de desenvolvimento (HS256, só dev).

## 2. Endpoints

| Método e path | Uso | Paginação |
| --- | --- | --- |
| `GET /api/v1/imaging/patients/{patient_id}/summary` | identificação clínica do paciente (gate de acesso do Imaging Workspace) | — |
| `GET /api/v1/imaging/patients/{patient_id}/timeline` | matriz DATA × MODALIDADE CLÍNICA | cursor, `limit` ≤ 200 (padrão 50) |
| `GET /api/v1/imaging/studies/{study_id}` | detalhe do estudo | — |
| `GET /api/v1/imaging/studies/{study_id}/series` | séries do estudo | cursor (padrão 100) |
| `GET /api/v1/imaging/series/{series_id}/instances` | instâncias da série | cursor (padrão 100) |
| `GET /api/v1/imaging/instances/{instance_id}` | instância + processamento + FrameManifest + derivatives | — |
| `GET /api/v1/imaging/instances/{instance_id}/derivatives` | todas as versões de derivatives | — |
| `GET /api/v1/imaging/derivatives/{derivative_id}/access` | **URL assinada temporária** | — |

O endpoint de 04C `GET /api/v1/admin/imaging/studies/{id}` continua existindo (uso
administrativo). O Viewer deve usar os endpoints acima.

### Paginação

```json
{ "items": [...], "next_cursor": "eyJkIjoiMjAyNi0wMy0xNSIsLi4ufQ", "limit": 50 }
```

- `next_cursor` é opaco e baseado em keyset (estável sob inserções).
- Para continuar, enviar `?cursor=<next_cursor>`. `null` indica que acabou.
- `limit` fora de `1..VIEWER_PAGE_SIZE_MAX` ou cursor inválido → 400 `INVALID_REQUEST`.
- Na timeline, os filtros `modality`, `laterality`, `device` e `status` são aplicados às
  entradas de cada página de **estudos**. Por isso uma página pode vir com menos itens que
  `limit`, ou vazia com `next_cursor` não nulo. Continue até `next_cursor = null`.

## 3. Enums

| Enum | Valores |
| --- | --- |
| `ProcessingStatus` | `RECEIVED` (original ainda não confirmado no storage) · `STORED` (armazenado, não processado) · `PROCESSING` · `READY` · `WARNING` (derivatives existem com ressalva técnica) · `FAILED` · `UNSUPPORTED` (não renderizável pela v1; o original continua disponível) |
| `ClinicalModality` | `OCT` · `FUNDUS` · `VISUAL_FIELD` · `TOPOGRAPHY` · `TOMOGRAPHY` · `ANGIOGRAPHY` · `BIOMETRY` · `DOCUMENT` · `UNKNOWN` |
| `Laterality` | `OD` · `OS` · `OU` · `UNKNOWN` — sempre presente, nunca `null`; `UNKNOWN` = não informado ou valor DICOM fora de R/L/B (não inferir) |
| `DerivativeType` | `THUMBNAIL` · `PREVIEW` (gerados) · `VIEWER` · `FRAME` · `MANIFEST` (reservados) |
| `classification` | `RENDERABLE_2D` · `MULTIFRAME` · `DOCUMENT` · `UNSUPPORTED` |

Regras de normalização: [DICOM_RENDERING_SUPPORT.md §7](DICOM_RENDERING_SUPPORT.md). Nada é
inferido de fabricante ou nome de arquivo. `TOMOGRAPHY` e `ANGIOGRAPHY` ainda não são produzidos.

**Status agregado** (estudo, série ou célula da timeline):
- algum `RECEIVED`/`STORED`/`PROCESSING` → `PROCESSING`;
- todos `READY` → `READY`;
- algum `READY`/`WARNING` → `WARNING`;
- algum `FAILED` → `FAILED`;
- senão → `UNSUPPORTED`.

## 4. DTOs e exemplos

### Timeline

`GET /api/v1/imaging/patients/{patient_id}/timeline?date_from=2026-01-01&date_to=2026-12-31&modality=OCT&laterality=OD&device=SYNTH&status=READY&limit=50&cursor=`

Cada item é **uma célula** da matriz: as séries de um estudo que compartilham a mesma
modalidade clínica. Um estudo com OCT e retinografia gera duas entradas com o mesmo `study_id`.

```json
{
  "patient_id": "5f1e6c2a-0000-4000-8000-000000000001",
  "items": [
    {
      "study_id": "0c325606-756a-44dc-a01e-1625218380dc",
      "study_instance_uid": "1.2.826.0.1.3680043.8.498.1234",
      "study_date": "2026-03-15",
      "study_time": "120000",
      "study_description": "SYNTHETIC OCT STUDY",
      "clinical_modality": "OCT",
      "dicom_modalities": ["OPT"],
      "laterality": "OD",
      "lateralities": ["OD"],
      "devices": [{ "manufacturer": "OCULAR-SYNTHETIC", "model": "SYNTH-OCT-LAB" }],
      "processing_status": "READY",
      "series_ids": ["427824fa-6346-4572-9646-88c285a94685"],
      "series_count": 1,
      "instance_count": 1,
      "thumbnail_derivative_id": "9a1d2c3e-0000-4000-8000-0000000000aa",
      "has_thumbnail": true
    }
  ],
  "next_cursor": null,
  "limit": 50
}
```

- `laterality` é o valor único da célula ou `UNKNOWN` quando as séries divergem; `lateralities`
  traz todos.
- Estudos ainda sem paciente associado (`UNMATCHED`) não aparecem na timeline de nenhum
  paciente.

### Patient summary

`GET /api/v1/imaging/patients/{id}/summary` → `PatientSummary` (exatamente estes campos):

```json
{
  "id": "dd6a28a8-0000-4000-8000-000000000001",
  "name": "PACIENTE TÉCNICO FICTÍCIO",
  "medical_record_number": "LAB-0001",
  "dob": "1980-02-03",
  "sex": "F"
}
```

| Campo | Tipo |
| --- | --- |
| `id` | uuid (string) |
| `name` | string |
| `medical_record_number`, `sex` | string \| null |
| `dob` | date `YYYY-MM-DD` \| null |

- Fonte: PostgreSQL OCULAR (`patients`), sempre filtrada pela organização da membership. É a
  autoridade de existência e acesso do paciente no Imaging Workspace; o Supabase/Readdy não
  participa.
- Nunca expõe e-mail, telefone, status, notas nem `organization_id`. O role do banco
  `ocular_gateway` nem consegue ler essas colunas (migrations 0007/0008).
- Paciente inexistente, id malformado ou de outra organização → **404 `NOT_FOUND`**, idênticos
  (sem oráculo de existência). Sem token → 401; sem membership ou role fora de
  `VIEWER_ALLOWED_ROLES` → 403.

### Study

`GET /api/v1/imaging/studies/{id}` → `StudyDetail`:

```json
{
  "id": "0c325606-…", "patient_id": null, "exam_id": null,
  "study_instance_uid": "1.2.826.0.1.3680043.8.498.1234",
  "study_date": "2026-03-15", "study_time": "120000", "study_description": "SYNTHETIC OCT STUDY",
  "dicom_modality": "OPT", "clinical_modalities": ["OCT"],
  "status": "unmatched", "match_result": "UNMATCHED",
  "processing_status": "READY", "series_count": 1, "instance_count": 1,
  "received_at": "2026-10-01T00:16:45Z", "updated_at": "2026-10-01T00:16:45Z"
}
```

`status` e `match_result` mantêm o vocabulário do Imaging Core (`src/types/imaging.ts`).
`match_result`: `MATCHED` (identificador único, automático) · `UNMATCHED` · `CONFLICT`
(ambíguo ou demografia contraditória; sem paciente) · `MANUAL` (associado explicitamente por
uma pessoa, auditado: `imaging.study.patient_linked`). Só estudos com `patient_id` aparecem na
timeline do paciente.

### Series

Item de `GET /studies/{id}/series` (`SeriesSummary`):

```json
{
  "id": "427824fa-…", "study_id": "0c325606-…",
  "series_instance_uid": "1.2.826.0.1.3680043.8.498.5678",
  "series_number": 1, "series_description": "SYNTHETIC MACULA CUBE",
  "dicom_modality": "OPT", "clinical_modality": "OCT", "laterality": "OD",
  "device": { "manufacturer": "OCULAR-SYNTHETIC", "model": "SYNTH-OCT-LAB" },
  "instance_count": 1, "processing_status": "READY",
  "thumbnail_derivative_id": "9a1d2c3e-…"
}
```

### Instances

Item de `GET /series/{id}/instances` (`InstanceSummary`):

```json
{
  "id": "bde6ff98-…", "series_id": "427824fa-…", "study_id": "0c325606-…",
  "sop_instance_uid": "1.2.826.0.1.3680043.8.498.9012",
  "sop_class_uid": "1.2.840.10008.5.1.4.1.1.77.1.5.4", "instance_number": 1,
  "rows": 496, "columns": 512, "number_of_frames": 128, "laterality": "OD",
  "processing_status": "READY", "classification": "MULTIFRAME",
  "processing_error_code": null,
  "thumbnail_derivative_id": "9a1d2c3e-…", "preview_derivative_id": "7b2e4f10-…"
}
```

`GET /instances/{id}` (`InstanceDetail`) acrescenta: `transfer_syntax_uid`,
`photometric_interpretation`, `bits_allocated`, `bits_stored`, `sha256` (do original),
`size_bytes`, `stored_at`, `processed_at`, `processing_pipeline_version`, `processing_warnings`,
`imaging_metadata` (modalidade, lateralidades, fabricante, modelo, nº de série do equipamento,
estação, dimensões) e:

```json
"frame_manifest": {
  "frame_count": 128, "frame_indexes": { "start": 0, "stop": 128 },
  "representative_frame_index": 64, "strategy": "middle_frame",
  "strategy_note": "technical visualization; not a clinical summary of the exam",
  "pipeline_version": 1
},
"derivatives": [ <DerivativeSummary>... ]
```

### Derivatives

`GET /api/v1/imaging/instances/{instance_id}/derivatives` → `DerivativeList` (objeto, **não**
array; **sem** `next_cursor`/`limit`, a lista é completa):

```json
{
  "instance_id": "c4d5e6f7-0000-4000-8000-000000000003",
  "items": [ <DerivativeSummary>, ... ]
}
```

`InstanceDetail.derivatives` traz a mesma lista (array de `DerivativeSummary`).

`DerivativeSummary` — todos os campos sempre presentes; **não há `instance_id`** no item
(use o `instance_id` do envelope ou o `id` da instância consultada):

| Campo | Tipo |
| --- | --- |
| `id` | uuid (string) |
| `derivative_type` | `THUMBNAIL` \| `PREVIEW` |
| `mime_type` | string (`image/webp`) |
| `width`, `height` | int \| null |
| `frame_index` | int \| null (`null` em imagens de 1 frame) |
| `size_bytes` | int \| null |
| `derivative_sha256`, `source_sha256` | string (hex) |
| `pipeline_name` | string |
| `pipeline_version`, `renderer_version` | int |
| `is_current` | bool |
| `created_at` | datetime ISO 8601 (UTC) |

```json
{
  "id": "7b2e4f10-…", "derivative_type": "PREVIEW", "mime_type": "image/webp",
  "width": 512, "height": 496, "frame_index": 64, "size_bytes": 48211,
  "derivative_sha256": "76c6e4fd…", "source_sha256": "15a25a53…",
  "pipeline_name": "ocular-imaging", "pipeline_version": 1, "renderer_version": 1,
  "is_current": true, "created_at": "2026-10-01T00:18:40Z"
}
```

- `GET /instances/{id}/derivatives` lista todas as versões (as antigas nunca são apagadas nem
  sobrescritas).
- Use as de `is_current: true`.
- `frame_index` é `null` em imagens de 1 frame.

### Access (URL assinada)

`GET /api/v1/imaging/derivatives/{id}/access`:

```json
{
  "derivative_id": "7b2e4f10-…", "derivative_type": "PREVIEW",
  "url": "http://127.0.0.1:59000/ocular-dicom-originals-dev/organizations/…/instances/…/derivatives/ocular-imaging-p1-r1/76c6e4fd…/preview.webp?X-Amz-Algorithm=…&X-Amz-Signature=…",
  "method": "GET", "expires_at": "2026-10-01T00:24:29Z",
  "mime_type": "image/webp", "width": 512, "height": 496, "frame_index": 64,
  "derivative_sha256": "76c6e4fd…"
}
```

- URL de **GET** pré-assinada, com validade de `VIEWER_SIGNED_URL_TTL_SECONDS` (300 s).
- O bucket é **privado**: a URL sem assinatura responde 403.
- O frontend nunca recebe credenciais de storage. Pode usar a URL direto em `<img src>`.
- **Não persistir nem logar a URL.** Pedir uma nova quando `expires_at` passar.
- Só há acesso a **derivatives**. O DICOM original não é exposto por esta API (WADO/DICOMweb
  ficam para depois).

## 4a. Ciclo de vida e revalidação

`processing_status` de uma instância: `RECEIVED → STORED → PROCESSING → READY` (ou `WARNING`,
`FAILED`, `UNSUPPORTED`). Estados terminais: `READY`, `WARNING`, `FAILED`, `UNSUPPORTED`.

- No primeiro processamento, enquanto não terminal, `thumbnail_derivative_id`/
  `preview_derivative_id` são `null` e `derivatives` é `[]`. Em `READY` e `WARNING` os dois ids
  estão preenchidos; em `FAILED`/`UNSUPPORTED` ficam `null`. Os ids vêm dos derivatives
  existentes: num reprocessamento por nova versão de pipeline, os anteriores continuam válidos
  até os novos existirem.
- **Revalidação recomendada:** com algum item não terminal (instância, série, estudo ou célula
  da timeline com status agregado `PROCESSING`), refazer o GET do recurso a cada ~5 s, com
  backoff até ~30 s, e parar quando ficar terminal. Não fazer cache de respostas
  (`Cache-Control: no-store`).
- A URL assinada expira em `expires_at` (5 min): pedir um novo `/access` antes de exibir ou
  ao receber 403 do storage. Cachear só pelo `derivative_id`.
- `FAILED`/`UNSUPPORTED` são terminais: não repetir o polling; o original continua guardado.

## 5. Erros

Mesmo envelope do Gateway:

```json
{ "error": { "code": "NOT_FOUND", "message": "Resource not found.", "requestId": "…", "correlationId": "…" } }
```

| HTTP | `code` |
| --- | --- |
| 400 | `INVALID_REQUEST` (cursor, `limit`, filtros inválidos) |
| 401 | `UNAUTHENTICATED` |
| 403 | `FORBIDDEN` |
| 404 | `NOT_FOUND` (inexistente, id malformado ou de outra organização) |
| 503 | `DATABASE_UNAVAILABLE` |

Toda resposta traz `X-Request-ID`, `X-Correlation-ID` e `Cache-Control: no-store`.

## 6. O que o Readdy precisa fazer

| Onde | Mudança |
| --- | --- |
| Config | `VITE_PUBLIC_GATEWAY_URL` (base da API Python); enviar o access token do Supabase como `Authorization: Bearer` |
| Timeline longitudinal | consumir `/patients/{id}/timeline` e montar a matriz (linhas = `study_date`, colunas = `clinical_modality`); paginar por `next_cursor`; `UNKNOWN` numa coluna própria |
| Thumbnails | para cada `thumbnail_derivative_id`, chamar `/derivatives/{id}/access` e usar `url` em `<img>`; renovar após `expires_at`; cachear apenas pelo `derivative_id` |
| Viewer Shell | `/studies/{id}/series` → `/series/{id}/instances` → `preview_derivative_id` → `/access` |
| Status | exibir `PROCESSING` (re-polling), `WARNING`, `FAILED`, `UNSUPPORTED` (com "original disponível; visualização não suportada"); não tratar `UNSUPPORTED` como erro do exame |
| Multiframe | mostrar "frame representativo técnico (n/N)" a partir de `frame_manifest`; não afirmar que representa o exame |
| OD/OS | usar `laterality`/`lateralities`; `UNKNOWN` sem inferência |
| Derivatives | `/instances/{id}/derivatives` é `{instance_id, items}`; o item não tem `instance_id` |
| RBAC | `physician` é aceito; 403 = sem membership ou role fora da lista |
| Tipos | `ImageDerivative` do frontend (`image_derivatives`) ≠ `imaging_derivatives` da API: mapear `derivative_type` maiúsculo; novos campos de proveniência (`source_sha256`, `pipeline_version`…) |
| Aviso | rotular as imagens como "visualização — não diagnóstico" onde o produto exigir |
| Multi-organização | enviar `X-Organization-ID` quando o usuário tiver mais de uma organização |
