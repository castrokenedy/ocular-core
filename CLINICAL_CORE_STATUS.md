# CLINICAL CORE — STATUS (Sprint 01)

Estado real do núcleo clínico após a Sprint 01. Não marcar como concluído o que
estiver parcialmente implementado.

## Fluxo ponta a ponta
- [x] Patients real (lista + cadastro persistindo no backend)
- [x] Patient Workspace real (rota /patients/:id por ID real, estado "não encontrado")
- [x] Exams real (criação a partir do prontuário, associada ao paciente)
- [x] Images real (upload para storage + metadados em `exam_images`)
- [x] Viewer real (contexto via URL patientId/examId/imageId; zoom/pan/reset/fullscreen)
- [x] Timeline real (eventos automáticos: patient.created, exam.created, image.uploaded, report.created, report.signed)
- [x] Reports real (lista + editor com autosave e assinatura)
- [x] Work Queue real (derivada de exams/reports: processing, ready, draft, review, error)

## Fundação
- [x] Tenant isolation (organizations + org_members + is_org_member)
- [x] RLS secure (dados clínicos exigem autenticação + vínculo de organização; sem leitura pública)
- [x] Audit (audit_logs + logAudit em operações críticas)
- [x] Types centralizados (src/types/clinical.ts)
- [x] Data access layer (src/services/*)
- [x] Build passing

## Pendências / limitações (não concluídas)
- [ ] Viewer: ferramentas avançadas (medição, ROI, anotação, sincronização de comparação) — desabilitadas, marcadas "em breve"
- [ ] Thumbnails dedicadas (usa imagem original via URL assinada)
- [ ] Dashboard com KPIs/gráficos reais (ainda em mock)
- [ ] RBAC com enforcement por role (apenas base de roles)
- [ ] DICOM / DICOMweb / Connector (apenas modelo preparado via `exams.source`)
- [ ] PDF documental no upload
- [ ] Patient Portal / Marketplace / Second Opinion / RetiSync / Ocular AI reais (protótipo)