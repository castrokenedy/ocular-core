# OCULAR — Clinical Imaging & Ophthalmology Management Platform

## 1. Project Description
OCULAR is an enterprise-grade B2B SaaS platform for modern ophthalmology clinics. It is the future "Ocular Clinical Core" — the central source of truth for patients, exams, medical imaging, devices, reports, timelines, and integrations.

- Target users: ophthalmologists, clinicians, technicians, and clinic administrators.
- Core value: unify the ophthalmic imaging workflow (OCT, retinography, visual field, angiography) with patient timelines, AI-assisted analysis, reporting, and device management in a single premium clinical workspace.
- Integrations: RetiSync (temporal image analysis — shared backend + iframe/deep-link integration, NOT recreated), Ocular AI (decision-support), Ocular ERP (operational events). These are external systems consumed by the Core.

## 2. Page Structure
- `/` — Landing page (marketing / venda da plataforma — reposicionada como "plataforma clínica enterprise de próxima geração", não mais SaaS self-service; sem "Começar gratis", CTA "Solicitar demonstração" via formulário)
- `/login` — Login (médico / clínica)
- `/signup` — Cadastro (médico / clínica)
- `/dashboard` — Dashboard (clinical operational overview)
- `/patients` — Patients list (search, filters, table)
- `/patients/:id` — Patient Clinical Workspace (header, clinical summary, timeline, exams, images)
- `/patients/:id/imaging` — Clinical Imaging Workspace (Viewer UX Foundation: workspaces, timeline longitudinal, Study→Series→Instances, Viewer shell, Compare, RetiSync placeholders)
- `/work-queue` — Operational work queue
- `/images` — Image gallery
- `/reports` — Reports / laudos module
- `/reports/:id` — Report editor
- `/report-templates` — Report template library (biblioteca de modelos por diagnóstico)
- `/second-opinion` — Second opinion requests (enviadas e recebidas)
- `/second-opinion/request/:patientId` — Fluxo de solicitação de segunda opinião
- `/marketplace` — Marketplace de equipamentos
- `/marketplace/:id` — Detalhe do anúncio
- `/marketplace/my` — Minhas transações
- `/marketplace/announce/:deviceId` — Anúncio de equipamento
- `/devices` — Device management
- `/devices/:id` — Detalhe do equipamento
- `/devices/integrations` — Device Integration Center
- `/devices/unmatched` — Unmatched Studies (Studies Pending Identification)
- `/connectors` — Conectores & Gateway (registro de conector, heartbeat, credenciais, sessões de ingestão, jobs de processamento, event log)
- `/portal` — Portal do paciente (login)
- `/portal/home` — Portal do paciente (início)
- `/portal/exams` — Portal do paciente (meus exames)
- `/portal/reports` — Portal do paciente (meus laudos)
- `/portal/history` — Portal do paciente (histórico)
- `/portal/shares` — Portal do paciente (compartilhamentos)
- `/portal/requests` — Portal do paciente (solicitações)
- `/retisync` — RetiSync Integration Hub: architecture diagram, shared backend status, dashboard URL configuration, iframe vs new-tab mode, available temporal comparisons, context passing via URL params (patientId, baselineExam, followupExam, modality, eye), implementation guide for both projects
- `/ocular-ai` — Ocular AI panel
- `/organizations` — Multi-tenant organization management
- `/settings` — Settings (profile, org, users, roles, integrations, devices, security, audit)
- `/settings/audit` — Audit log
- `/integrations` — Integration Center (Ocular ERP, RetiSync, Ocular AI, DICOM, Ocular Connector)

## 3. Core Features
- [x] Landing page de apresentação e venda da plataforma
- [x] Autenticação real (login/cadastro de médico e clínica) com criação de perfil e proteção de rotas
- [x] Lista de pacientes lendo direto do banco (fluxo ponta-a-ponta)
- [x] RetiSync conectado ao backend compartilhado (status real de conexão)
- [x] App shell: sidebar, header (global search, notifications, org status, user)
- [x] Dashboard: KPI cards, exam volume chart, modality chart, work queue, recent activity, device status
- [x] Patients table with search/filters
- [x] Patient Clinical Workspace: header, clinical summary, longitudinal timeline with event filters
- [x] Patient Workspace — Exams (cards/table with type, date, device, eye, status, thumbnail, report, AI)
- [x] Patient Workspace — Images (gallery, pagination, filters, grouping)
- [x] Clinical Viewer: exam list / large image / metadata panel, toolbar (zoom/pan/reset/compare/sync/measurement/ROI/annotation/fullscreen), side-by-side comparison
- [x] RetiSync Temporal Analysis: baseline/follow-up/alignment/ROI/quantitative/comparison workflow
- [x] Ocular AI panel: status, image quality, findings, confidence, model, date + disclaimer
- [x] Reports module: table + report editor (template, findings, diagnosis, impression, signature)
- [x] Work Queue: categories with quick actions
- [x] Devices: management cards/table
- [x] Device Integration Center: ZEISS/TOPCON/HEIDELBERG/Manual + future protocols (DICOM, DICOMweb, Ocular Connector, Folder Import, API, Manual)
- [x] Unmatched Studies: match/create/ignore actions
- [x] Organizations: multi-tenant management
- [x] Settings: profile, org, users, roles, integrations, devices, security, audit
- [x] Audit log
- [x] Integration Center (ERP/RetiSync/AI/DICOM/Connector)

## 4. Data Model Design
Readdy Backend conectado. O schema clínico foi criado e populado com os dados realistas que já existiam nos mocks. Tabelas:
- `profiles` (papel: medico | clinica | paciente, ligado ao auth)
- `patients`, `exams`, `reports`, `report_templates`
- `devices`, `partner_doctors`, `specialists`
- `second_opinions` (exames em JSONB), `marketplace_listings` (histórico/contato em JSONB), `marketplace_transactions`
- `daily_patients`, `daily_exams`, `ai_analyses`, `timeline_events`, `progression_trends`

RLS: modelo seguro por organização (tenant). Dados clínicos (patients, exams, reports, timeline_events, devices, exam_images, audit_logs) exigem usuário autenticado E vínculo com a organização (`is_org_member(organization_id)`). Não há mais leitura pública de dados clínicos. `profiles` mantém política própria (cada usuário gerencia o seu). Tabelas auxiliares (report_templates, specialists, partner_doctors, ai_analyses, progression_trends, daily_*) exigem autenticação.

## 5. Backend / Third-party Integration Plan
- Database: **Readdy Backend conectado**. Schema + seed prontos. Autenticação real de médicos/clínica ativa (email + senha, perfil em `profiles`), lista de pacientes e status do RetiSync lendo do banco. Próximo passo: trocar os demais mocks (exames, laudos, fila) por leitura/escrita no banco.
- Shopify: Not needed.
- Stripe / payments: Not needed for this MVP.
- External systems (RetiSync, Ocular AI, Ocular ERP): represented as visual/conceptual integration interfaces only.

## 6. Development Phase Plan

### Phase 1: App Shell + Dashboard
- Goal: Establish the premium clinical design system, app layout (sidebar + header), and a complete operational dashboard.
- Deliverable: Sidebar navigation, header (search/notifications/org/user), Dashboard with KPI cards, exam volume + modality charts, work queue, recent activity, device status.

### Phase 2: Patients + Patient Clinical Workspace
- Deliverable: Patients table (search/filters), Patient Workspace header, clinical summary, longitudinal timeline with event filters.

### Phase 3: Patient Workspace — Exams & Images
- Deliverable: Exams list (cards/table), Images gallery (pagination, filters, grouping).

### Phase 4: Clinical Viewer
- Deliverable: Premium viewer (exam list / large image / metadata), toolbar, side-by-side comparison mode, RetiSync & Ocular AI buttons.

### Phase 5: RetiSync + Ocular AI
- Deliverable: RetiSync temporal analysis workflow; Ocular AI panel with disclaimer.

### Phase 6: Reports
- Deliverable: Reports table + report editor (template, findings, diagnosis, impression, signature).

### Phase 7: Work Queue + Devices + Unmatched Studies
- Deliverable: Work queue screen, device management, device integration center, unmatched studies.

### Phase 8: Organizations + Settings + Audit + Integration Center
- Deliverable: Multi-tenant org management, settings (audit etc.), integration center incl. Ocular ERP.

## 7. SPRINT 01 — REAL CLINICAL CORE

Objetivo: transformar o núcleo clínico de protótipo com mocks em fluxo real ponta a ponta
(paciente → exame → imagens → timeline → viewer → laudo → work queue), com persistência no
Readdy Backend.

### 7.1 Tabelas alteradas / criadas (migrações incrementais, não destrutivas)
- Criadas: `organizations`, `org_members`, `exam_images`, `audit_logs`.
- `patients`: + organization_id, medical_record_number, email, phone, notes, updated_at.
- `exams`: + organization_id, performed_at, device_id, accession_number, study_instance_uid, source, observations, updated_at.
- `reports`: + organization_id, patient_id, exam_id, physician_id, template_id, diagnosis, recommendations, signed_at, updated_at.
- `timeline_events`: + organization_id, patient_id, event_type, entity_type, entity_id, occurred_at, metadata (jsonb).
- `devices`: + organization_id.
- Seed/backfill: organização padrão (`00000000-...-0001`), membership para perfis existentes, prontuários gerados, vínculos patient_id/exam_id em laudos, normalização de status (pt → enum en: draft/review/signed, ready/processing/reported).

### 7.2 Services criados (data access layer)
`src/services/`: `patients.service.ts`, `exams.service.ts`, `images.service.ts`, `reports.service.ts`, `timeline.service.ts`, `workQueue.service.ts`. Hooks correspondentes em `src/hooks/` (usePatients, usePatient, usePatientExams, useExamImages/usePatientImages, usePatientTimeline, useReports, useWorkQueue) sobre `useAsyncData` (loading/error/reload padronizados).

### 7.3 Tipos centralizados
`src/types/clinical.ts` (Patient, Exam, ExamImage, Report, TimelineEvent, Device) + `src/lib/clinicalStatus.ts` (labels/tons de status em PT, tipos de exame, modalidades, olhos).

### 7.4 Mocks removidos do fluxo clínico
Patients, patient workspace (header, resumo, progressão, exams, images, timeline), reports (lista + editor), work queue, viewer, galeria de imagens e viewer não importam mais `@/mocks/*`. Arquivos de mock permanecem no repositório apenas como legado (não usados pelo Clinical Core).

### 7.5 Storage
Bucket privado `private`. Upload via `supabase.storage.from('private').upload()`. Estrutura:
`organizations/{org}/patients/{patient}/exams/{exam}/original/{file}`. Exibição via URL assinada (`createSignedUrls`), nunca URLs públicas diretas.

### 7.6 RLS / Tenant
- `is_org_member(org)` e `current_org_id()` (SECURITY DEFINER) + trigger `handle_new_profile` que vincula novos usuários à organização padrão.
- Políticas clínicas por organização; sem leitura pública.

### 7.7 Auditoria
`audit_logs` + `logAudit()` em patient.created/updated, exam.created, image.uploaded, report.created/updated/signed. Não registra conteúdo clínico completo.

### 7.8 Rotas afetadas
`/patients`, `/patients/:id`, `/images`, `/viewer`, `/reports`, `/reports/:id`, `/work-queue`, `/dashboard` (widget de fila real).

### 7.9 Limitações restantes (não concluídas nesta sprint)
- Viewer: ferramentas avançadas (medição, ROI, anotação, compare com sincronização real, LUT/janela) marcadas como "em breve" e desabilitadas — não fake.
- Dashboard: KPIs e gráficos ainda usam dados agregados mock (`@/mocks/dashboard`).
- Sem geração de thumbnails (usa a imagem original via URL assinada com preview).
- Sem DICOM/DICOMweb/connector; modelo de exame preparado (`source`).
- Sem RBAC de enforcement (base de roles preparada em `org_members.role`).
- Portal do paciente, marketplace, second opinion, RetiSync, Ocular AI permanecem protótipo.

## 8. SPRINT 02 — IMAGING CORE + DICOM DATA MODEL + INGESTION FOUNDATION

Objetivo: evoluir de `EXAM → IMAGES` para `PATIENT → EXAM → STUDY → SERIES → INSTANCE →
DERIVATIVES → VIEWER`, preparando a fundação para DICOM / DICOMweb / Ocular Gateway /
Ocular Connector / RetiSync / Ocular AI — sem quebrar a Sprint 01.

### 8.1 Tabelas criadas (migrações incrementais, não destrutivas)
- `imaging_studies` (organization_id, patient_id, exam_id, device_id, study_instance_uid, accession_number, study_date/time, study_description, modality, source, status, match_result/confidence, *_raw do paciente, metadata, received_at). Índice único `(organization_id, study_instance_uid)`.
- `imaging_series` (study_id, series_instance_uid, series_number, series_description, modality, body_part, laterality, instance_count, metadata).
- `imaging_instances` (study_id, series_id, sop_instance_uid, sop_class_uid, instance_number, storage_path, mime_type, transfer_syntax_uid, rows, columns, photometric_interpretation, bits_allocated/stored, number_of_frames, metadata). Índice único `(organization_id, sop_instance_uid)`.
- `image_derivatives` (instance_id, type thumbnail/preview/viewer/ai/retisync/other, storage_path, mime_type, width, height).
- `devices`: + station_name, ae_title, ip_address, last_seen_at, integration_type, modality, updated_at.

### 8.2 RLS / Tenant
Todas as tabelas de imagem com RLS por organização (`is_org_member(organization_id)`), sem SELECT público. Mesmo modelo seguro da Sprint 01.

### 8.3 Camada de dados / tipos / contratos
- `src/types/imaging.ts` (ImagingStudy, ImagingSeries, ImagingInstance, ImageDerivative, ImagingSource, ImagingStatus, ViewerImage, PatientMatchResult, AIAnalysisRequest, RetiSyncContext, StudyWithSeries, ExamImaging).
- `src/lib/imagingStatus.ts` (status PT, sources, pipeline de ingestão, integração de devices, "Status não monitorado").
- `src/lib/imagingContracts.ts` (`buildRetiSyncContext`, `buildAIAnalysisRequest`, payload do Gateway).
- `src/services/imaging.service.ts` (listStudies/getStudy/listSeries/getSeries/listInstances/getViewerImages/createStudy/createSeries/createInstance/matchStudyToPatient/linkStudyToExam/archiveStudy/matchDeviceForStudy, + modelo unificado `loadExamImaging`/`loadPatientImaging` e helper `createStudyFromExam`).
- `src/services/patientMatching.service.ts` (matching por prioridade; CONFLICT não associa).
- `src/services/devices.service.ts` (equipamentos reais; sem status fictício).
- Hooks `src/hooks/useImaging.ts` (useImagingStudy, useImagingStudies, usePatientStudies, useUnmatchedStudies, useStudySeries, useSeriesInstances, useExamImaging, usePatientImaging, useViewerImages).

### 8.4 Modelo unificado e compatibilidade
`exam_images` permanece funcionando (Sprint 01). O frontend consome `ViewerImage` com origem `legacy` | `imaging`; dedupe por `storage_path`.

### 8.5 Telas atualizadas
- **Viewer**: navega Estudos → Séries → Instâncias; zoom/pan/reset/fullscreen reais; metadados de estudo/série/instância.
- **Estudos Sem Correspondência**: real (associar a paciente, criar paciente, arquivar, ver metadata, sugestões do matching) — sem mocks.
- **Equipamentos / Central de Integração / Detalhe**: dados reais, sem status inventado ("Status não monitorado").
- **Dashboard**: KPIs reais de imagem (Estudos Hoje, Sem Correspondência, Processando, Erros) + widget "Atividade de Imagem Recente" + lista real de equipamentos.
- **Work Queue**: + Estudos sem correspondência / em processamento / erros de imagem.
- **Patient Workspace**: nova aba **Estudos** (Study/Series/Instances + criação a partir de um exame, para teste sem DICOM).

### 8.6 Auditoria
`imaging.study.received`, `imaging.study.matched`, `imaging.study.archived`, `imaging.instance.created`.

### 8.7 Documentação
`IMAGING_CORE_STATUS.md`, `OCULAR_GATEWAY_ARCHITECTURE.md`, `OCULAR_CONNECTOR_SPEC.md`.

### 8.8 Limitações restantes (não concluídas — não marcar como pronto)
- Geração real de thumbnails/preview (tabela criada, processamento server-side pendente).
- Ingestão DICOM real (depende do Ocular Gateway/Connector).
- Renderização multi-frame DICOM (`number_of_frames` apenas armazenado).
- RBAC com enforcement; PDF documental; Portal/Marketplace/Second Opinion/RetiSync/Ocular AI reais.

## 9. SPRINT 03 — CONNECTOR + INGESTION PIPELINE + PROCESSAMENTO ASSÍNCRONO + OBSERVABILIDADE

Objetivo: fundação de uma arquitetura capaz de evoluir de 1 para 1000+ clínicas, com
conectores, ingestão idempotente, processamento assíncrono e observabilidade — sem
reconstruir o domínio clínico.

### 9.1 Tabelas (já existentes no backend — reutilizadas, sem migração destrutiva)
`connectors`, `connector_credentials`, `ingestion_sessions`, `processing_jobs`, `event_log`
(RLS por organização ativa; `ingestion_sessions_idem_uniq` garante idempotência).

### 9.2 Tipos / libs
- `src/types/connector.ts` (Connector, ConnectorCredential, IngestionSession, ProcessingJob, EventLogEntry, resultados de validação).
- `src/lib/connectorStatus.ts` (labels/tons PT, saúde do conector, pipeline de ingestão, tipos de job).
- `src/lib/eventLog.ts` (catálogo de eventos + `logEvent` append-only).

### 9.3 Services
- `connectors.service.ts` (listar, registrar + emitir credencial, heartbeat, revogar credencial/conector, validar credencial).
- `ingestion.service.ts` (criar sessão **idempotente**, listar, avançar status).
- `processingJobs.service.ts` (enfileirar, listar, mudar status, reprocessar).
- `eventLog.service.ts` (ler eventos).

### 9.4 Hooks
`useConnectors`, `useConnectorCredentials`, `useIngestionSessions`, `useProcessingJobs`, `useEventLog` (`src/hooks/useConnectors.ts`).

### 9.5 Telas
- Nova rota **`/connectors`** — Conectores & Gateway com abas: Conectores, Ingestão, Processamento, Event Log.
- Patient Workspace: `AiReportsSection` e `QuickAccess` sem dados fictícios.
- Dashboard: `ChartsSection` com agregações reais (exames/período + modalidade) e empty state.

### 9.6 Documentação
`SCALING_ARCHITECTURE.md`, `CONNECTOR_PIPELINE_STATUS.md`.

### 9.7 Limitações restantes (não concluídas — não marcar como pronto)
- Heartbeat acionado manualmente na interface (sem agente real ainda).
- Validação de credencial era feita no cliente (resolvido na Sprint 04A — migrou para o backend).
- Workers reais (SQS/EventBridge + CPU/GPU) não implementados — jobs são registrados, não executados.
- DICOM real, thumbnails/preview e RBAC de enforcement permanecem pendentes.

## 10. SPRINT 04A — OCULAR GATEWAY (adapter temporário + contrato)

Objetivo: criar a fronteira backend de ingestão e autenticação machine-to-machine,
preparando a migração para o Ocular Gateway Python/FastAPI externo — sem reconstruir o domínio.

### 10.1 Arquitetura de camadas
- **Readdy Backend Functions**: `TEMPORARY GATEWAY ADAPTER — ACTIVE` (funcional, hospedado).
- **Python/FastAPI Gateway**: `EXTERNAL SERVICE — PLANNED` (desenvolvido externamente; deploy futuro na AWS).
- Fluxo alvo: `Connector → Python/FastAPI Gateway → Object Storage → Queue → Imaging Core → CPU/GPU Workers`.

### 10.2 Backend Functions (novas)
- `gateway-connector-api` (verify_jwt=false; auth por Connector Token Bearer): `GET /health/live`, `GET /health/ready`, `GET /api/v1/connectors/me`, `POST /api/v1/connectors/heartbeat`, `POST /api/v1/ingestion/sessions` (idempotente via `Idempotency-Key`), `GET /api/v1/ingestion/sessions/{id}`, `POST /api/v1/ingestion/sessions/{id}/complete` (→ `processing_job` `dicom_validation`, ACK 202).
- `gateway-admin` (verify_jwt=true; user JWT + organização resolvida server-side): `connectors.register`, `connectors.revoke`, `credentials.issue`, `credentials.revoke`.

### 10.3 Segurança
- Autenticação M2M 100% server-side; token `oc_live_<random>` gerado/hasheado no backend (só hash persistido), revogação com efeito imediato.
- `organization_id` do cliente nunca é autoridade — cross-tenant rejeitado (HTTP 403).
- `request_id` + `correlation_id`; error model padronizado; logs estruturados (JSON) sem segredos; `audit_logs` + `event_log`. Máquina de estados de ingestão com transições válidas.
- Detalhes em `SECURITY_ARCHITECTURE.md`.

### 10.4 Frontend
- Removida a autenticação de connector do browser (validação, geração e hashing de token).
- `connectors.service.ts` só lê (RLS) e delega escritas ao Admin API; `ingestion.service.ts` virou somente leitura.
- Novo `SimulatorPanel` (aba **Simulador** em `/connectors`) reproduz o connector real enviando o token ao Gateway; `TestCredentialModal` (validação no cliente) removido.
- `IngestionPanel` agora é somente leitura (observabilidade).

### 10.5 Documentação
- `GATEWAY_API_CONTRACT.md` (contrato de referência v1), `GATEWAY_FOUNDATION_STATUS.md`, `SECURITY_ARCHITECTURE.md`; `OCULAR_GATEWAY_ARCHITECTURE.md` atualizado.

### 10.6 Limitações restantes (não concluídas — não marcar como pronto)
- Python/FastAPI Gateway não implementado nesta sprint (externo).
- Rate limiting, storage abstraction/presigned upload, workers reais (SQS/EventBridge + CPU/GPU) e CORS com allowlist de produção pendentes.

## 11. SPRINT 05 — VIEWER UX FOUNDATION (Clinical Imaging Workspace)

Objetivo: fundação de frontend do **OCULAR Clinical Imaging Workspace** — experiência clínica
centrada em Paciente → Histórico longitudinal → Modalidades → Estudos → Séries → Imagens →
Viewer → Compare. Sprint **exclusivamente de frontend**; não implementa DICOM, IA, RetiSync real,
registration, OpenCV nem novas Backend Functions. Não alterou Gateway Adapter, Clinical Core,
Imaging Core, Patient Matching, Work Queue, Connector UI, Admin, auth ou tenant isolation.

### 11.1 Nova rota
- `/patients/:id/imaging` — Imaging Workspace. Entrada pelo botão **Imaging Workspace** no Patient Workspace.

### 11.2 Estrutura
- Header compacto (nome, prontuário, nascimento/idade, sexo, unidade, contadores).
- LEFT: Clinical Workspaces (General/Retina/Glaucoma/Cornea/Anterior/Documents) — somente o que existe é `ready`; o resto é "Coming soon".
- CENTRAL: Study → Series → Instances browser + Viewer Shell (layout 1×1…3×1) ou Compare Workspace.
- RIGHT: Timeline Longitudinal (matriz DATA × MODALIDADE + visão por ano + filtros + legenda + seleção p/ Compare).

### 11.3 Tipos (estendidos em `src/types/imaging.ts`, sem duplicar)
`ClinicalModality`, `Laterality`, `ProcessingStatus`, `TimelineCellStatus`, `ImagingTimelineEntry`,
`ImagingTimeline`, `ViewportLayout`, `ViewerLoadState`, `ViewportDataset`, `ViewerViewport`,
`CompareSelection`, `ViewportSyncAxis`, `ViewportSyncState`, `RetiSyncMode`, `RetiSyncModeMeta`,
`ClinicalWorkspaceGroup/Item/Section`.

### 11.4 Libs / Services / Hooks
- `lib/imagingModalities.ts`, `lib/viewerWorkspaces.ts`, `lib/imagingTimeline.ts` (helpers puros de UI).
- `services/imagingTimeline.service.ts` (timeline real: studies + exams, lateralidade real das séries).
- `services/viewer.service.ts` (datasets de viewport, estados, OD/OS, Compare, ProcessingStatus).
- `hooks/useImagingTimeline.ts`, `hooks/useDevices.ts`.

### 11.5 Dados
Somente dados reais (`imaging_studies`, `imaging_series`, `imaging_instances`, `exams`, `devices`).
Estados vazios reais. **Nenhuma fixture** foi necessária. Nenhum exame fictício exibido.

### 11.6 Limitações restantes (não concluídas — não marcar como pronto)
- Sem derivados reais (thumbnail/preview): usa o original via URL assinada; sem derivado -> UNSUPPORTED.
- Analises clínicas quantitativas, RetiSync real (overlay/flicker/difference/alignment/ROI) e
  registration anatômico pendentes. Synchronize é somente estado de UI.
- Ferramentas de brilho/contraste, medição e anotação desabilitadas ("em breve").
- Multi-frame DICOM não renderizado.

### 11.7 Documentação
`OCULAR_VIEWER_ARCHITECTURE.md`.

## 12. SPRINT 04E-B — REAL VIEWER INTEGRATION (Python Viewer API)

Objetivo: conectar as interfaces do Clinical Imaging Workspace (já existentes) ao
**Ocular Python Viewer API** real, sem redesenhar UI e sem processar DICOM no browser.
Contrato autoritativo: `gateway/docs/VIEWER_API_CONTRACT.md` (v1). Nada de endpoints/DTOs/enums
inventados. Nenhuma alteração no backend Python.

### 12.1 Arquitetura
`Readdy UI → services → ocularApi.client (JWT + X-Organization-ID) → Ocular Python Viewer API → PostgreSQL + Object Storage`.
O transporte é escolhido em `hooks/useImagingSource.ts`: Viewer API Python quando
`VITE_PUBLIC_GATEWAY_URL` está configurado; senão Readdy Backend (fallback LEGACY).

### 12.2 Artefatos criados
- `types/viewerApi.ts` (DTOs/enums literais do contrato).
- `lib/ocularViewerMappers.ts` (API DTO → domínio).
- `services/ocularApi.client.ts` (config/JWT/tenant/Abort/erros).
- `services/ocularViewerApi.service.ts` (endpoints `/api/v1/imaging/*`).
- `services/derivativeAccess.service.ts` (signed URL: cache por id + expires_at + single-flight).
- `hooks/useOcularImaging.ts`, `hooks/useImagingSource.ts`, `hooks/useDerivativeUrl.ts`.
- `pages/imaging-workspace/components/DerivativeThumb.tsx` (thumbnail lazy).

### 12.3 Alterados
`types/imaging.ts` (+`UNKNOWN`, proveniência de derivative, `FrameManifest`, `ImagingWorkspaceSource`),
`lib/imagingModalities.ts` (+`processingStatusToCellStatus`), `services/viewer.service.ts`,
`pages/imaging-workspace/page.tsx` e componentes (Viewport, ViewerShell, StudySeriesBrowser, LongitudinalTimelinePanel).

### 12.4 Dados / regras
Cursor pagination (`next_cursor`), THUMBNAIL (browser) vs PREVIEW (viewer/compare), `original.dcm`
**nunca** como imagem, estados `RECEIVED…UNSUPPORTED`, polling moderado só do que processa,
frame representativo técnico. Sem fixtures novas.

### 12.5 Documentação
`READDY_IMAGING_MIGRATION_STATUS.md`; `OCULAR_VIEWER_ARCHITECTURE.md` §18.

### 12.6 Limitações / bloqueios (não concluídas — não marcar como pronto)
- **Bloqueio:** `org_members.role = physician` fora de `VIEWER_ALLOWED_ROLES` → 403 até ajuste no backend.
- Sem Local Lab acessível a partir do Readdy: validado por contrato + build; teste ponta-a-ponta real pendente.
- `VITE_PUBLIC_GATEWAY_URL` precisa ser configurado por ambiente para ativar o path Python.
- Modelo de derivative do frontend (`image_derivatives`) difere do da API — convivem.
- **(resolvido na 04E-C)** Envelope de `/instances/{id}/derivatives` alinhado ao backend real (`{ instance_id, items }`); normalização defensiva removida.

## 13. SPRINT 04E-C — FRONTEND CLOSURE / VIEWER CONTRACT ALIGNMENT

Objetivo: fechar a integração frontend da Sprint 04E, alinhando o frontend ao contrato do
Viewer API e corrigindo o stale state de processamento. **Nenhuma** feature clínica nova,
**nenhum** redesenho de Viewer, **nenhum** novo backend. Não alterou o backend Python.

### 13.1 Correção do lifecycle PROCESSING → READY (§8/§9/§11)
- `hooks/useOcularImaging.ts`: mantém o último `ProcessingStatus` por estudo e, na transição de
  estado pendente → terminal, **revalida** `Study/Series/Instances` já carregados (force),
  obtendo `thumbnail_derivative_id`/`preview_derivative_id` **sem reload de página**.
- Thumbnail e PREVIEW passam a aparecer automaticamente após READY (também no Compare).
- **Stale-state protection:** request identity (generation guard) por Study/Series + guarda de paciente.
- **Merge de polling corrigido:** o tick usa modo "refresh" (primeira página é autoridade), evitando
  status/derivative ids obsoletos na timeline; paginação continua em modo "append" (sem duplicar).

### 13.2 Contract alignment
- Derivative DTO: `instance_id` **removido** do item (04E-C); o `instance_id` vem do envelope da resposta.
- `listInstanceDerivatives`: consome o envelope real `{ instance_id, items }` (`ApiInstanceDerivativesResponse`);
  a implementação anterior que tratava a resposta inteira como `ApiDerivativeSummary[]` foi removida.
- `UNKNOWN` preservado (modalidade em coluna própria; conversão `laterality` isolada no mapper).
- Fallback Readdy **não** mascara erro do Python quando `VITE_PUBLIC_GATEWAY_URL` está configurado.
- RBAC: frontend não implementa autorização paralela; `physician` não é bloqueado nem reescrito localmente.

### 13.3 Documentação
`READDY_IMAGING_MIGRATION_STATUS.md` (incl. **LOCAL E2E VALIDATION**), `OCULAR_VIEWER_ARCHITECTURE.md` §19.

### 13.4 Limitações restantes (não concluídas — não marcar como pronto)
- E2E local pendente de execução (sem Local Lab acessível a partir do Readdy).
- `physician` ainda depende de ajuste em `VIEWER_ALLOWED_ROLES` no backend Python.
- Virtualização da timeline e sincronização de viewport real (eixos frame/slice/crosshair) pendentes.