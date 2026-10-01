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

---

## Três estágios de evolução arquitetural

> ⚠️ **O adapter HTTPS (Readdy Backend Functions) é uma arquitetura TRANSITÓRIA — NÃO é
> a arquitetura definitiva do Ocular Gateway.** Ele existe apenas para manter o produto
> funcional enquanto o Ocular Gateway Python/FastAPI é desenvolvido externamente.
> O Readdy **não** deve ser tratado como dependência obrigatória da arquitetura de produção.

### ESTÁGIO 1 — ATUAL (protótipo funcional)

```
Ocular Web
   │
   ▼
Readdy Backend Functions   ← adapter HTTPS (TRANSITÓRIO)
   │
   ▼
Readdy Managed Database
```

- Todo o produto roda sobre React + Readdy Backend.
- O **Ocular Gateway Python pode interoperar com o ambiente atual através dos contratos
  HTTPS** (`GATEWAY_API_CONTRACT.md`) sempre que necessário — o contrato é a única fronteira.
- Limitação estrutural reconhecida: o Readdy Backend é gerenciado e **não expõe `DATABASE_URL`**
  nem conexão Postgres direta; integração externa se dá por HTTPS, não por TCP.

### ESTÁGIO 2 — DESENVOLVIMENTO / MIGRAÇÃO (coexistência)

```
Ocular Web
   │
   ▼
combinação temporária: Readdy Backend Functions  +  APIs Python

Ocular Gateway Python (externo)
   │
   ├── PostgreSQL próprio
   ├── Object Storage próprio
   └── Workers próprios
```

- Coexistência intencional: o frontend continua funcionando contra o adapter enquanto
  o Gateway Python assume **por domínio**, um de cada vez.
- **Migração gradual por domínio — nunca big-bang.** O contrato HTTP atual permanece como
  **fronteira de compatibilidade**: trocar a implementação de um domínio não exige alterar
  o frontend nem os conectores.
- Ao final do Estágio 2, cada domínio migrado aponta para o serviço Python correspondente;
  os não migrados seguem no adapter.

### ESTÁGIO 3 — ARQUITETURA DE PRODUÇÃO (alvo definitivo)

```
Ocular Web
   │
   ▼
Load Balancer / APIs OCULAR
   │
   ▼
Ocular APIs / Gateway (stateless)
   │
   ├── RDS PostgreSQL Multi-AZ
   ├── S3 (object storage)
   ├── SQS
   ├── EventBridge
   ├── Redis (quando necessário)
   ├── CPU Workers
   ├── GPU Workers
   ├── RetiSync
   └── Ocular AI
```

- O Gateway Python/FastAPI é a autoridade de ingestão e autenticação M2M.
- Escala horizontal atrás de Load Balancer; estado crítico só em persistência (nunca em memória).
- **Readdy não faz parte deste estágio** — foi referência de Estágio 1, não dependência de produção.

### Fronteira de compatibilidade (durante toda a migração)

O contrato HTTP descrito em `GATEWAY_API_CONTRACT.md` (rotas, verbos, headers, payloads,
códigos de erro, `request_id`/`correlation_id`) é a **fronteira estável** entre os estágios.
Ele permite que cada domínio troque de implementação (Readdy → Python) sem tocar no frontend.

---

## Estado alvo (TARGET) — detalhamento do Estágio 3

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

### Mapeamento Estágio 1 → Estágio 3

| Hoje — Estágio 1 (Readdy Backend) | Amanhã — Estágio 3 (AWS)              |
| --------------------------------- | ------------------------------------- |
| Postgres gerenciado               | RDS PostgreSQL Multi-AZ               |
| Storage privado (URL assinada)    | S3 + CloudFront (signed URLs)         |
| `processing_jobs` (tabela)        | SQS / EventBridge + workers (CPU/GPU) |
| `event_log`                       | Event bus + observabilidade           |
| Backend Functions (adapter HTTPS) | Stateless APIs atrás do Load Balancer |
| RLS por organização               | RLS + autenticação de serviço no LB   |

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