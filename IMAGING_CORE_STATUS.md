# IMAGING CORE — STATUS (Sprint 02)

Estado real do Imaging Core após a Sprint 02. Não marcar como concluído o que
estiver apenas como interface ou estrutura.

## Modelo de imagem
- [x] Imaging Studies (`imaging_studies`) — entrada, matching, status, metadados DICOM
- [x] Series (`imaging_series`) — 1:N com estudo
- [x] Instances (`imaging_instances`) — 1:N com série, tags DICOM em colunas + `metadata`
- [x] Derivatives (`image_derivatives`) — tabela criada (geração real de thumbnail/preview pendente)
- [x] Viewer integration — navega Estudos → Séries → Instâncias (zoom/pan/reset/fullscreen reais)
- [x] Patient matching (`patientMatching.service`) — prioridade por prontuário → id externo → nome+nascimento → nome+sexo; CONFLICT não associa
- [x] Unmatched Studies — real (associar/criar paciente/arquivar/metadata) sem mocks
- [x] Device matching — por serial/station; sem duplicar equipamento
- [x] Tenant isolation — todas as tabelas de imagem com `organization_id` + RLS por organização
- [x] RLS — sem SELECT público em dados de imagem médica
- [x] Audit — imaging.study.received/matched/archived, imaging.instance.created
- [x] Dashboard imaging KPIs — Estudos Hoje, Sem Correspondência, Processando, Erros de Imagem
- [x] Work Queue imaging — Estudos sem correspondência / processando / erros de imagem
- [x] RetiSync contract (`buildRetiSyncContext`)
- [x] Ocular AI contract (`AIAnalysisRequest` / `buildAIAnalysisRequest`)
- [x] Build passing

## Compatibilidade com a Sprint 01
- [x] `exam_images` mantido — uploads continuam funcionando
- [x] Modelo unificado `ViewerImage` (origem `legacy` | `imaging`) — o frontend não
      precisa saber de onde a imagem veio
- [x] Dedupe por `storage_path` (imagem legada promovida a instância não aparece 2x)

## Pendências / limitações (não concluídas — não marcar como pronto)
- [ ] Geração real de thumbnails/preview (tabela `image_derivatives` criada, mas nenhum
      processamento server-side implementado; o Viewer usa o original via URL assinada)
- [ ] Ingestão DICOM real (C-STORE/DIMSE/DICOMweb) — depende do Ocular Gateway
- [ ] Multi-frame DICOM: `number_of_frames` é armazenado; renderização multi-frame não implementada
- [ ] RBAC com enforcement por role (apenas base de roles)
- [ ] PDF documental no upload
- [ ] Portal do paciente / Marketplace / Second Opinion / RetiSync / Ocular AI (protótipo)

## Fluxo de teste manual (sem DICOM)
1. Login → 2. Criar paciente → 3. Criar exame OCT → 4. Subir imagens no exame →
5. Aba **Estudos** → "Criar estudo" (gera Study + Series + Instances a partir das imagens) →
6. Abrir no Viewer e navegar entre séries/instâncias → 7. Em Estudos Sem Correspondência,
associar um estudo a um paciente → 8. Conferir Timeline, Auditoria e Work Queue →
9. Recarregar a página e confirmar persistência.