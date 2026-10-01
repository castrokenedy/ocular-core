# OCULAR — Imaging Processing Architecture (Sprint 04E-A)

```
ImagingInstance (stored)                       Gateway HTTP (FastAPI)
   │  DicomIngestionService cria o job              └ Viewer API: leitura + URL assinada
   ▼  (mesma transação do pending→stored)
processing_jobs  (type dicom_validation, entity imaging_instance, pipeline_version 1)
   │  claim: UPDATE … WHERE id = (SELECT … FOR UPDATE SKIP LOCKED) + lease
   ▼
ImagingWorker (processo/container separado: python -m app.worker)
   │  heartbeat → imaging_workers
   ▼
ImagingProcessingService
   │  baixa o ORIGINAL (cópia temporária) → confere SHA-256
   ▼
ImagingPipeline (puro, em thread)   classify → render 1 frame → WebP THUMBNAIL + PREVIEW
   ▼
ObjectStorageProvider (write-once)  …/instances/{id}/derivatives/ocular-imaging-p1-r1/{sha16}/thumbnail.webp
   ▼
1 transação: imaging_derivatives (ON CONFLICT DO NOTHING) + imaging_instances.processing_* + event_log
```

Módulos: `app/imaging/` (vocabulary, classifier, render, pipeline: sem I/O), `app/services/
imaging_processing.py`, `app/workers/queue.py` (JobQueue + PostgresJobQueue),
`app/workers/imaging_worker.py`, `app/worker.py` (entrypoint), `app/services/viewer.py`,
`app/api/routes/viewer.py`.

## 1. Fila e ciclo de vida do job

| processing_jobs.status | Equivale a | Transição |
| --- | --- | --- |
| `queued` | PENDING | criado na ingestão (automático) ou no backfill |
| `running` | PROCESSING | claim: `worker_id`, `lease_expires_at = now() + lease`, `attempts + 1`, `started_at` |
| `retrying` | RETRY | falha transitória: `next_attempt_at = now() + backoff(jitter)`, `last_error_code` |
| `succeeded` | COMPLETED | READY, WARNING ou UNSUPPORTED (nada a repetir) |
| `failed` | FAILED | falha determinística (`DECODE_FAILED`, `SOURCE_CHECKSUM_MISMATCH`…) ou `MAX_ATTEMPTS_EXCEEDED` |

- **Exclusividade:**
  - o claim é um único `UPDATE` sobre um `SELECT … FOR UPDATE SKIP LOCKED LIMIT 1`; dois workers
    nunca pegam o mesmo job (teste com 20 claims concorrentes para 6 jobs);
  - `complete`/`retry`/`fail` só valem se `worker_id` ainda for o dono e `status = running`.
- **Crash recovery:**
  - o lease é renovado a cada `lease/3` enquanto o job roda;
  - se o processo morrer, o lease expira (`IMAGING_WORKER_LEASE_SECONDS` = 300) e qualquer
    worker reivindica o job (`attempts + 1`);
  - o dono antigo não consegue mais concluir (teste
    `test_crashed_worker_job_is_recovered_after_lease_expiry`).
- **Retry:**
  - `min(MAX, BASE · 2^(attempts-1))`, sorteado em `[metade, total]`;
  - padrões 10 s → 600 s;
  - `max_attempts` (5) esgotado → `failed`.
- **Uma vez por versão:** índice único `ux_processing_jobs_imaging (entity_id, type,
  pipeline_version) WHERE entity_type = 'imaging_instance'`. O replay da ingestão não cria job
  (a transição pending→stored acontece uma única vez), e o backfill é idempotente.
- **Futuro SQS:** `JobQueue` é a interface:
  - claim ≈ ReceiveMessage + visibility timeout;
  - complete ≈ DeleteMessage;
  - retry ≈ ChangeMessageVisibility.

  O serviço de processamento não muda.

## 2. Idempotência, versionamento e proveniência

- Chave de unicidade do derivative (índice `ux_imaging_derivatives_provenance`):
  `organization_id + instance_id + source_sha256 + derivative_type + pipeline_name +
  pipeline_version + renderer_version + COALESCE(frame_index, -1)`.
- Chave de storage **determinística**:
  - pasta `ocular-imaging-p{pipeline}-r{renderer}/{source_sha256[:16]}/{tipo}[-f{frame}].webp`;
  - reprocessar regrava os mesmos bytes (write-once aceita conteúdo idêntico) e o `INSERT …
    ON CONFLICT DO NOTHING` não cria linha nova;
  - eventos só para linhas realmente inseridas e mudanças reais de estado.
- **Nova `PIPELINE_VERSION` ou `RENDERER_VERSION` → novas chaves e novas linhas**; as antigas
  ficam (`is_current = false` na API).
- Se a mesma chave aparecer com bytes diferentes (o renderer mudou sem bump de versão), nada é
  sobrescrito: `FAILED DERIVATIVE_KEY_CONFLICT` e log de erro.
- Cada linha permite reconstruir: instância, `source_sha256`, pipeline/versões, frame,
  `rendering_params` (janela, rescale, estratégia de VOI), `derivative_sha256`, `size_bytes`,
  `created_at`.

## 3. Falhas

| Falha | Efeito | Recuperação |
| --- | --- | --- |
| storage indisponível (download/put) | job `retrying` | próximo attempt |
| banco cai antes da transação final | job `retrying` (ou lease expira) | objetos já gravados são reaproveitados (mesma chave) |
| decodificação / formato | instância `FAILED`/`UNSUPPORTED`, job encerrado | nova versão do pipeline/codec + backfill |
| original divergente do SHA-256 | `FAILED SOURCE_CHECKSUM_MISMATCH`, nada renderizado | investigação |
| exceção inesperada | job `retrying` (`UNEXPECTED_ERROR`), worker continua | — |

Nenhuma falha altera o original, a linha `imaging_instances` (exceto `processing_*`) ou o
acesso ao original. O worker processa os outros jobs normalmente (teste
`test_failure_isolation`). Objetos de derivative gravados sem linha (banco caiu
definitivamente) são órfãos inofensivos e regeneráveis (débito: varredura).

## 4. Eventos (event_log, sem PHI)

| Evento | Quando (uma vez por mudança real) |
| --- | --- |
| `imaging.processing.started` | primeira tentativa de uma instância nunca processada |
| `imaging.derivative.created` | cada linha de derivative inserida |
| `imaging.processing.completed` / `.warning` / `.failed` / `.unsupported` | mudança de estado terminal |

## 5. Segurança

- Role `ocular_worker` (NOLOGIN, sem BYPASSRLS, migration 0006):
  - `processing_jobs` e `imaging_workers`: leitura e update entre tenants (a fila contém só
    ids, códigos e checksums);
  - dados de imagem: leitura e escrita **apenas** dentro do `app.organization_id` que o worker
    define por job (RLS);
  - sem DELETE (teste `test_worker_runs_as_least_privilege_role`).
- Viewer API: JWT + membership + role; 404 para outro tenant em todos os endpoints, incluindo
  `/access` (teste `test_tenant_isolation_everywhere`).
- URLs assinadas nunca são logadas; o bucket é privado.
- Em Docker, as URLs são assinadas para `S3_PRESIGN_ENDPOINT_URL` (endereço que o navegador
  alcança), não para o host interno `minio:9000`.

## 6. Health e observabilidade do worker

- Heartbeat em `imaging_workers` (`worker_id`, hostname, `pipeline_version`,
  `last_heartbeat_at`, `jobs_processed`, status).
- `python -m app.worker healthcheck` faz o HEALTHCHECK do container comparando a idade do
  heartbeat do próprio hostname com 3× o intervalo. Não há servidor HTTP.
- `python -m app.cli worker-status` lista os workers.
- Logs JSON com `correlation_id` (o da ingestão / item do connector), `organization_id`,
  `study_id`, `series_id`, `instance_id`, `job_id`, `worker_id`, `pipeline_version`. Nunca
  PatientName, PatientID, BirthDate, pixels, token ou URL assinada (testes
  `test_logs_have_ids_but_no_phi`, `test_signed_url_is_never_logged`).
