# OCULAR — SCALING ARCHITECTURE (fundação)

> Objetivo: evoluir de **1 clínica** para **1000+ clínicas** sem reconstruir o domínio.
> Não rodamos na AWS ainda — este documento define o caminho arquitetural e o que já
> está pronto na camada atual (React + Readdy Backend + Clinical Core modular).

## Princípios

- START SIMPLE.
- DESIGN FOR FAILURE.
- SCALE HORIZONTALLY.
- PROCESS ASYNCHRONOUSLY.
- MAKE OPERATIONS IDEMPOTENT.
- ISOLATE FAILURES.
- NEVER LOSE A CLINICAL EXAM.

## Estado atual (CURRENT)

```
React SPA (Vite)
   │
   ▼
Readdy Backend (Auth · Database · Storage · Edge Functions)
   │
   ▼
Modular Clinical Core
   ├── Clinical Core   (patients · exams · reports · timeline · work queue)
   └── Imaging Core    (studies · series · instances · derivatives)
        │
        └── Connector / Ingestion Pipeline
              connectors · connector_credentials
              ingestion_sessions (idempotentes)
              processing_jobs (assíncrono)
              event_log (append-only)
```

Já preparado nesta fundação:
- **Tenant isolation** por `organization_id` + RLS em todas as tabelas clínicas/de imagem/pipeline.
- **Idempotência** garantida no banco (`ingestion_sessions_idem_uniq`, `StudyInstanceUID`, `SOPInstanceUID`).
- **Processamento assíncrono** modelado (`processing_jobs` com tentativas, prioridade, erro).
- **Observabilidade** por eventos (`event_log` append-only) + `audit_logs` de operações críticas.
- **Credenciais** de conector com token exibido uma única vez e armazenado apenas como hash; revogação imediata.

## Estado alvo (TARGET)

```
CloudFront / WAF
   │
   ▼
Load Balancer
   │
   ▼
Stateless APIs  ──►  Redis (cache/fila)
   │                      │
   ▼                      ▼
RDS PostgreSQL (Multi-AZ)   SQS / EventBridge
   │                              │
   ▼                              ▼
S3 (object storage)        CPU Workers · GPU Workers
   │                              │
   ▼                              ▼
Observability            Ocular AI · RetiSync
```

### Mapeamento CURRENT → TARGET

| Hoje (Readdy Backend)          | Amanhã (AWS)                          |
| ------------------------------ | ------------------------------------- |
| Postgres gerenciado            | RDS PostgreSQL Multi-AZ               |
| Storage privado (URL assinada) | S3 + CloudFront (signed URLs)         |
| `processing_jobs` (tabela)     | SQS / EventBridge + workers (CPU/GPU) |
| `event_log`                    | Event bus + observabilidade           |
| Edge Functions                 | Stateless APIs atrás do Load Balancer |
| RLS por organização            | RLS + autenticação de serviço no LB   |

O domínio (Clinical Core / Imaging Core) **não muda** — apenas a infraestrutura ao redor.
É exatamente por isso que a fundação foi desenhada com idempotência, eventos e jobs
isolados desde o início.

## Fronteiras que já respeitam o alvo

- O **navegador nunca é servidor DICOM** — a ingestão depende do Ocular Gateway/Connector.
- Operações de pipeline são **idempotentes** e podem ser reprocessadas com segurança.
- Falhas são **isoladas** por job (tentativas + erro), sem derrubar o fluxo clínico.
- Nenhum dado clínico é lido sem contexto de organização.

## Ver também

- `OCULAR_GATEWAY_ARCHITECTURE.md` — serviço de ingestão.
- `OCULAR_CONNECTOR_SPEC.md` — agente on-premises.
- `CONNECTOR_PIPELINE_STATUS.md` — estado real da Sprint 03.