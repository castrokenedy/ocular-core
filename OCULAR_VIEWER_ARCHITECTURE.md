# OCULAR VIEWER ARCHITECTURE — Clinical Imaging Workspace (Sprint 05)

Fundação de frontend para o futuro **OCULAR Clinical Imaging Workspace**.
Esta sprint é **exclusivamente de experiência clínica/frontend** — não implementa
processamento DICOM, IA, RetiSync real, OpenCV, registration nem novos Backend Functions.

> Inspiração funcional: PACS / ophthalmology viewers modernos e o conceito de leitura
> estruturada estilo ZEISS FORUM. **Sem** copiar branding, assets ou identidade visual de terceiros.
> Identidade própria OCULAR.

---

## 1. Princípios

- **Honestidade clínica:** nada que não exista aparece como existente. Itens futuros são
  `disabled` + "Coming soon".
- **Nunca inventar dados:** sem exames fictícios exibidos como reais. Estados vazios são reais.
- **Backend boundary:** a UI **não** chama o banco espalhada pelos componentes — passa por services.
- **Reuso:** tipos existentes (`ImagingStudy`, `ImagingSeries`, `ImagingInstance`, `ViewerImage`)
  foram estendidos, não duplicados.
- **Sem interpretar DICOM no browser:** a UI consome apenas derivados/URLs já resolvidos.

---

## 2. Fluxo clínico

```
Paciente
  → Histórico longitudinal (Timeline: Matriz DATA × MODALIDADE / Anual)
  → Modalidade
  → Study Browser (Study → Series → Instances)
  → Viewer (shell + grade de viewports)
  → Compare (2–4 estudos, RetiSync, Synchronize)
```

O médico entende rapidamente: quais exames existem, quando, qual olho, qual modalidade,
o que é comparável, quais estudos têm imagens e quais análises estão disponíveis.

---

## 3. Estrutura de tela (desktop médico 1920×1080)

```
┌── Header compacto (nome, prontuário, idade/nascimento, sexo, unidade, contadores)
├─────────────┬──────────────────────────────────────────┬───────────────────────────┐
│ LEFT        │ CENTRAL                                  │ RIGHT                     │
│ Clinical    │  ├─ Study/Series/Instances browser       │ Timeline Longitudinal     │
│ Workspaces  │  └─ Viewer Shell (toolbar + viewports)   │ (Matriz / Anual + filtros │
│ (General,   │     ou Compare Workspace                 │  + legenda + seleção)     │
│  Retina,    │                                          │                           │
│  Glaucoma,  │                                          │                           │
│  Cornea,    │                                          │                           │
│  Anterior,  │                                          │                           │
│  Documents) │                                          │                           │
└─────────────┴──────────────────────────────────────────┴───────────────────────────┘
```

- **Left sidebar** — workspaces clínicos expansíveis. Apenas `Imaging Viewer`, `Compare`
  e `Documents → Reports` (rota real `/reports`) estão `ready`. Todo o resto = Coming soon.
- **Central** — navegação Study → Series → Instances + Viewer (ou Compare).
- **Right** — matriz longitudinal + visão por ano + filtros + legenda + seleção p/ Compare.

---

## 4. Timeline longitudinal

- Matriz **DATA × MODALIDADE** (linhas = datas, colunas = modalidades presentes).
- Modalidades são **conceitos clínicos**, nunca fabricante:
  `OCT · FUNDUS · VISUAL_FIELD · TOPOGRAPHY · TOMOGRAPHY · ANGIOGRAPHY · BIOMETRY · DOCUMENT`.
- Visão alternativa **por ano** (2026 / 2025 / 2024 …) com agrupamento, para navegar
  historicamente sem voltar à tela anterior.
- Entradas vêm de **dados reais**: `imaging_studies` (com lateralidade real das séries) e
  exames clínicos sem estudo estruturado (`exams`).

### Filtros
Básico sempre visível: busca por data + modalidade.
Avançados (recolhidos): período (12m/24m/60m), lateralidade (OD/OS/OU/NA), status, equipamento/unidade.

---

## 5. Status visual (sem depender só de cor)

| Estado | Forma | Ícone |
|---|---|---|
| available | círculo cheio | — |
| selected | círculo + anel | — |
| processing | círculo vazado | spinner |
| warning | losango/alerta | `ri-alert-line` |
| unavailable | traço | — |

Legenda discreta + `title`/tooltip em cada célula. Cada estado tem forma/ícone distintos,
portanto a informação não depende apenas da cor.

---

## 6. Study Browser → Series Browser → Instances

- **Study**: data, modalidade, laterality, device, series count, instance count, status,
  origem. Não exibe informação inexistente.
- **Series**: número, descrição, modalidade, laterality, contagem de instâncias.
- **Instances**: thumbnails quando há derivado/URL; caso contrário **placeholder técnico
  elegante** (ícone + "sem pré-visualização"). **Nunca imagem médica falsa.**

---

## 7. Viewer Shell

- **Toolbar real:** zoom ±, reset, pan, fit, 1:1 (aprox.), tela cheia,
  seletor de layout (1×1, 1×2, 2×1, 2×2, 3×1), Synchronize.
- **Preparadas (disabled):** brilho/contraste, medição, anotação.
- **Estados:** `EMPTY · LOADING · PROCESSING · READY · ERROR · UNSUPPORTED`
  (`UNSUPPORTED` = existe instância mas nenhum derivado renderizável — honesto, sem fingir).

---

## 8. OD / OS / OU

- Lateralidade **nunca inferida**: quando a metadata não informa, exibe "não informada".
- **Compare OD/OS** resolve um par real OD × OS do mesmo conceito clínico
  (`resolveOdOsPair`) e abre lado a lado. Se não existir par, o controle fica desabilitado.

---

## 9. Compare Workspace

- A timeline permite selecionar **2–4 estudos** (modo "Comparar"); botão **COMPARE** abre o workspace.
- Cada viewport mostra **data, hora, modalidade, lateralidade e equipamento**.
- **RetiSync** integrado ao Compare: `Side by Side` disponível; `Overlay`, `Flicker`,
  `Difference`, `Smart Alignment`, `ROI Tracking` = placeholders (coming soon). Sem processamento falso.

---

## 10. Synchronize vs. Registration (distinção conceitual)

- **VIEWPORT SYNCHRONIZATION** (nesta sprint): apenas **estado de UI** — zoom/pan.
  Eixos `frame`, `slice`, `crosshair` existem como opções preparadas (disabled).
- **ANATOMICAL REGISTRATION**: **não** é responsabilidade do Viewer. Será do **RetiSync**.
  A UI deixa isso explícito nos textos do controle e do painel RetiSync.

---

## 11. Domain types (frontend)

Estendidos em `src/types/imaging.ts` (reuso do modelo existente, sem duplicar):

- `ClinicalModality`, `Laterality`
- `ProcessingStatus` (estados do futuro Processing Worker)
- `TimelineCellStatus`, `ImagingTimelineEntry`, `ImagingTimeline`
- `ViewportLayout`, `ViewerLoadState`, `ViewportDataset`, `ViewerViewport`
- `CompareSelection`, `ViewportSyncAxis`, `ViewportSyncState`
- `RetiSyncMode`, `RetiSyncModeMeta`
- `ClinicalWorkspaceGroup`, `ClinicalWorkspaceItem`, `ClinicalWorkspaceSection`

---

## 12. Camada de serviços (backend boundary)

Permite trocar **Readdy Backend → Ocular Python API** sem reescrever componentes.

| Camada | Arquivo | Papel |
|---|---|---|
| imagingService | `services/imaging.service.ts` | Studies/Series/Instances (existente) |
| timelineService (imagem) | `services/imagingTimeline.service.ts` | Timeline longitudinal (studies + exams) |
| viewerService | `services/viewer.service.ts` | Datasets de viewport, estados, OD/OS, Compare |
| hooks | `hooks/useImagingTimeline.ts`, `hooks/useDevices.ts` | Loading/erro/reload padronizados |

Helpers puros de UI: `lib/imagingModalities.ts`, `lib/viewerWorkspaces.ts`, `lib/imagingTimeline.ts`.

---

## 13. Processing status & Derivatives

- `ProcessingStatus` documenta: `RECEIVED → STORED → PROCESSING → READY | WARNING | FAILED | UNSUPPORTED`.
  Mapeado a partir do status real do estudo (`processingStatusFromStudy`). **Nenhum processamento backend criado.**
- Derivados: a UI consome `thumbnail` → `preview` → `original` quando existirem (`ViewerImage`).
  Nenhuma transformação de DICOM no frontend.

---

## 14. Responsividade

- **Prioridade:** desktop médico (1920×1080 / monitores 24–32").
- Funciona em notebook (rail de estudos oculto abaixo de `lg`, timeline abaixo de `xl`).
- **Mobile:** experiência de Viewer não é completa por design — prioriza histórico/timeline.

---

## 15. Performance

- Timeline não carrega todas as imagens de uma vez.
- Séries renderizam no máximo 24 thumbnails visíveis por vez.
- Preparado para lazy loading / virtualização / paginação-cursor no service layer
  (a timeline pode conter centenas de exames no futuro).

---

## 16. O que este sprint NÃO implementa

DICOM parsing, C-STORE, pynetdicom, pydicom, OpenCV, registration real, RetiSync real,
IA, segmentação, análise quantitativa, diagnóstico, upload S3, Gateway, Connector.
Esses pertencem ao backend/processing pipeline (Python/FastAPI) e ao RetiSync.

---

## 17. Integração necessária com o Python Gateway (próxima sprint)

> **Status atualizado na Sprint 04E-B:** a integração real com o **Ocular Python Viewer API**
> foi implementada. Ver `READDY_IMAGING_MIGRATION_STATUS.md` para o estado completo e os débitos.

O contrato HTTP atual (`GATEWAY_API_CONTRACT.md`) permanece como **fronteira de compatibilidade**.
Para o Viewer receber dados reais do pipeline, o Gateway deve prover (futuro):

1. **Derivados:** geração de `thumbnail` / `preview` / `viewer` e exposição de URL
   (hoje a UI usa o original via URL assinada).
2. **Lateralidade/metadata normalizada** por Study/Series (hoje derivada de
   `imaging_series.laterality` e `exams.eye`).
3. **Status de processamento** por instância/estudo no vocabulário `ProcessingStatus`.
4. **Contrato de comparison context** para o RetiSync (baseline/follow-up + ROI),
   consumindo `buildRetiSyncContext` já existente.

---

## 18. Integração real com o Viewer API Python (Sprint 04E-B)

O Clinical Imaging Workspace passa a operar **contra o Viewer API real**
(`gateway/docs/VIEWER_API_CONTRACT.md`, v1) quando `VITE_PUBLIC_GATEWAY_URL` está configurado;
caso contrário, mantém o **Readdy Backend** como fallback (LEGACY). Os componentes não mudam.

```
Readdy UI → services → ocularApi.client (JWT + X-Organization-ID) → Ocular Python Viewer API
                                                                   → PostgreSQL + Object Storage
```

- **Transporte:** `hooks/useImagingSource.ts` escolhe Readdy ou Python uma única vez.
- **Timeline:** `GET /api/v1/imaging/patients/{id}/timeline` com **cursor** (`next_cursor`),
  coluna própria para `UNKNOWN`, filtros aplicados por página (dívida backend documentada).
- **Study/Series/Instance:** `GET /studies/{id}`, `/studies/{id}/series`, `/series/{id}/instances`
  com **lazy loading** (não carrega todas as instâncias de uma vez).
- **Derivatives:** **THUMBNAIL** para o browser (lazy via IntersectionObserver),
  **PREVIEW** para o Viewer e o Compare. `original.dcm` **nunca** é usado como imagem.
- **Signed URL:** `GET /derivatives/{id}/access`; cache em memória por `derivative_id`
  respeitando `expires_at`; renovação automática antes de expirar (limite de 1 tentativa por imagem).
- **Estados:** `RECEIVED · STORED · PROCESSING · READY · WARNING · FAILED · UNSUPPORTED`;
  polling moderado (15s) apenas enquanto há itens em processamento.
- **Frame representativo:** exibido como "Frame representativo (n/i)" do `frame_manifest`;
  multiframe completo fica para uma sprint futura.
- **Erros:** `400/401/403/404/503` mapeados; `403` não se confunde com "não encontrado";
  `404` cross-tenant não revela existência.

> **Bloqueio conhecido:** `org_members.role = physician` não está no conjunto padrão
> `VIEWER_ALLOWED_ROLES` → ajustar no backend. O frontend **não** implementa autorização paralela
> (não bloqueia `physician`). Ver `READDY_IMAGING_MIGRATION_STATUS.md §8`.

---

## 19. Contract alignment & E2E readiness (Sprint 04E-C)

Sprint de **fechamento** da integração frontend 04E — sem novas features clínicas.

- **`PROCESSING → READY` revalida os recursos selecionados** (`useOcularImaging`): quando o estudo
  transiciona para um estado terminal, `Study/Series/Instances` já carregados são re-lidos para
  obter `thumbnail_derivative_id`/`preview_derivative_id` **sem reload de página**. Thumbnail e
  PREVIEW aparecem automaticamente quando o derivado existe.
- **Stale-state protection:** request identity (generation guard) por Study/Series + guarda de
  paciente — resposta atrasada de Study A não sobrescreve a seleção de Study B.
- **Polling corrigido:** o tick usa modo "refresh" (a primeira página é autoridade), evitando que
  status antigos permaneçam na timeline.
- **Derivatives endpoint:** normalização defensiva removida; envelope alinhado ao array documentado
  pelo contrato. **`imaging_derivatives` (Viewer API) é canônico** no novo Viewer; `image_derivatives`
  (legado) permanece isolado para telas antigas (sem migração destrutiva).
- **`UNKNOWN` preservado:** a modalidade `UNKNOWN` tem coluna própria; a conversão `UNKNOWN → NA` de
  lateralidade fica **isolada no mapper** (`ocularViewerMappers`).
- **Fallback Readdy não mascara erro do Python:** com `VITE_PUBLIC_GATEWAY_URL` configurado, um erro
  do Viewer API é exibido como erro real — sem fallback silencioso.
- **E2E:** integração validada por **contrato + build**; a execução ponta-a-ponta fica **pendente**
  por limitação ambiental (ver `READDY_IMAGING_MIGRATION_STATUS.md §22` — LOCAL E2E VALIDATION).