# CONNECTOR & INGESTION PIPELINE — STATUS (Sprint 03)

Estado real do pipeline de integração após a Sprint 03. Não marcar como concluído o
que estiver apenas como interface ou estrutura.

## Connector & credenciais
- [x] Registro de conector persistido no backend (`connectors`)
- [x] Emissão de credencial de ingestão (`connector_credentials`) — token exibido uma única vez, armazenado só como hash (SHA-256)
- [x] Heartbeat real atualizando `last_seen_at` + métricas (fila, disco, equipamentos)
- [x] Saúde do conector **honesta** (Online agora / Ativo há X / Sem comunicação / Nunca comunicou) — sem inventar conectividade
- [x] Revogação de credencial individual e do conector inteiro (revoga todas as ativas)
- [x] Validação de credencial: **credencial revogada não é aceita** (motivo `revoked`)

## Ingestão (idempotente)
- [x] Sessão de ingestão persistida (`ingestion_sessions`)
- [x] Idempotência garantida no banco (`ingestion_sessions_idem_uniq` em `organization_id + idempotency_key`)
- [x] Repetir a mesma idempotency key **não duplica** (retorna a existente + evento `ingestion.session.duplicate`)
- [x] Avanço de status pelo pipeline (created → receiving → validating → matching → processing → ready/unmatched/error/completed)

## Processamento assíncrono
- [x] Jobs persistidos (`processing_jobs`) com tipo, entidade, prioridade, tentativas e erro
- [x] Mudança de status (queued / running / retrying / succeeded / failed / cancelled)
- [x] Reprocesso seguro (incrementa tentativas, devolve à fila)

## Segurança & tenant
- [x] RLS por organização em `connectors`, `connector_credentials`, `ingestion_sessions`, `processing_jobs`, `event_log`
- [x] Sem SELECT público em nenhuma tabela do pipeline
- [x] Toda escrita carrega `organization_id`

## Observabilidade & auditoria
- [x] `event_log` append-only (connector.*, ingestion.*, processing.job.*)
- [x] `audit_logs` para operações críticas (registro/revogação de conector e credencial, criação/mudança de job)
- [x] Aba Event Log com filtro por tipo e payload expansível

## Dados fictícios removidos do Clinical Core
- [x] Patient Workspace: `AiReportsSection` deixou de usar `@/mocks/patientClinical` (IA em empty state honesto; laudos reais)
- [x] Patient Workspace: `QuickAccess` sem números/datas/percentuais inventados
- [x] Dashboard: `ChartsSection` sem `@/mocks/dashboard` — agregações reais (exames/período e distribuição por modalidade) com empty state

## Arquitetura de escala
- [x] `SCALING_ARCHITECTURE.md` (CURRENT → TARGET, 1 → 1000+ clínicas)

## Pendências / limitações (não concluídas — não marcar como pronto)
- [ ] Heartbeat é acionado manualmente na interface (não há agente real emitindo sinal periódico ainda)
- [ ] Validação de credencial é feita no cliente (o Gateway real validará server-side)
- [ ] Workers reais de processamento (SQS/EventBridge + CPU/GPU) não implementados — jobs são registrados, não executados
- [ ] DICOM real (C-STORE / DIMSE / DICOMweb) depende do Ocular Gateway/Connector
- [ ] Geração real de thumbnails/preview (derivatives) pendente
- [ ] RBAC com enforcement por role ainda não aplicado às ações sensíveis

## Fluxo de teste manual (Sprint 03)
1. Login → 2. **Conectores** → Registrar conector (copiar token) → 3. ver o conector na lista →
4. "Enviar heartbeat" → 5. conferir "Último heartbeat"/"Online agora" →
6. aba **Ingestão** → Nova sessão (idempotency key) → 7. criar de novo com a mesmíssima chave →
8. confirmar "nenhuma duplicata" → 9. aba **Processamento** → Novo job →
10. Iniciar/Concluir/Falhar/Reprocessar → 11. aba **Event Log** (conferir eventos) →
12. abrir **Credenciais** do conector → Revogar → Testar credencial (deve ser recusada) →
13. Patient Workspace sem IA fictícia → 14. Dashboard sem métricas fictícias →
15. recarregar → 16. confirmar persistência.