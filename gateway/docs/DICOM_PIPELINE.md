# OCULAR — Pipeline DICOM

Estado: **pipeline persistente** (Sprint 04C) sobre a fundação da Sprint 04B. Um arquivo DICOM
local é validado, tem o SHA-256 calculado, o original é gravado imutável no object storage
(MinIO/S3) e Study/Series/Instance são persistidos no PostgreSQL (`DicomIngestionService`,
`app/services/dicom_ingestion.py`). Não há ainda recepção de rede (C-STORE), upload HTTP do
connector nem worker. Consistência DB ↔ storage: [STORAGE_CONSISTENCY.md](STORAGE_CONSISTENCY.md).
Ambiente: [LOCAL_LAB.md](LOCAL_LAB.md).

## 1. Fluxo alvo

```
 Equipamento (OCT · retinografia · angiografia)
      │  DICOM C-STORE / arquivo                        [FUTURO: Connector na clínica]
      ▼
 Connector (on-premises)
      │  HTTPS · Bearer oc_live_… · scopes · Idempotency-Key
      ▼
 Gateway ── POST /ingestion/sessions ─────────────────── [PRONTO]
      │     upload do original (URL pré-assinada)        [FUTURO: endpoint de upload; S3 pronto]
      │     arquivo local → CLI ingest-dicom             [PRONTO: DicomIngestionService]
      ▼
 SHA-256 do arquivo original                              [PRONTO: app/dicom/checksum.py]
      ▼
 Validação  VALID / VALID_WITH_WARNINGS / INVALID         [PRONTO: app/dicom/validator.py]
      ▼
 Metadata (UIDs · equipamento · imagem | PHI isolada)     [PRONTO: app/dicom/metadata.py]
      ▼
 Study / Series / Instance (DTO de domínio)               [PRONTO: app/domain/imaging/records.py]
      ▼
 Matching de paciente → MATCHED / UNMATCHED / CONFLICT    [PRONTO: sem candidatos → UNMATCHED; nunca cria paciente]
      ▼
 TX A: Study/Series (ON CONFLICT) + intenção da Instance (storage_status=pending)   [PRONTO]
      ▼
 Original IMUTÁVEL no object storage (MinIO/S3)            [PRONTO: S3StorageProvider]
   chave: organizations/{org}/studies/{study}/series/{series}/instances/{instance}/original.dcm
   If-None-Match: * (write-once) · x-amz-checksum-sha256 verificado pelo servidor
      ▼
 TX B: pending → stored · instance_count · eventos · job dicom_validation · auditoria  [PRONTO]
      ▼
 POST /ingestion/sessions/{id}/complete → processing_job  [PRONTO: idempotente]
      ▼
 Imaging worker: classificação + THUMBNAIL/PREVIEW (WebP)  [PRONTO: Sprint 04E-A]
      ▼
 Imaging Core: imaging_studies / imaging_series / imaging_instances   [PRONTO: migration 0005, banco local]
```

## 2. Garantias

| Garantia | Como | Teste |
| --- | --- | --- |
| Original nunca é modificado | aberto só com `"rb"`; parse com `stop_before_pixels=True`; nada é escrito | `test_valid_file_is_read_and_checksummed` (bytes e mtime iguais) |
| Checksum do original | SHA-256 em streaming, sobre os bytes exatos | `test_checksum_is_deterministic` |
| Nome do arquivo não é identidade | identidade = Study/Series/SOP Instance UID; `original_filename` nunca é derivado | `test_file_name_is_not_identity`, `test_build_imaging_graph` |
| Identificadores não são "corrigidos" | UIDs guardados exatamente como vieram; datas inválidas ficam `None` + valor bruto | `test_malformed_uid_is_invalid_and_not_corrected`, `test_parse_dicom_date_never_guesses` |
| Arquivo não-DICOM rejeitado | exige preâmbulo `DICM` (`force=False`) | `test_non_dicom_is_rejected`, `test_file_without_meta_is_rejected` |
| Storage write-once | reescrever a mesma chave só com bytes idênticos; checksum verificado | `test_put_object_is_write_once`, `test_put_object_verifies_checksum` |
| Chave de objeto sem PHI | só UUIDs tipados | `test_original_keys_contain_only_technical_uuids` |

## 3. Validação

| Código | Severidade | Quando |
| --- | --- | --- |
| `FILE_UNREADABLE` / `FILE_TOO_LARGE` / `NOT_DICOM` | erro | não abre, excede o limite (4 GiB), sem preâmbulo DICOM ou estrutura truncada |
| `UID_MISSING` | erro (Study/Series/SOP Instance) · aviso (SOP Class) | atributo ausente |
| `UID_INVALID` | erro | caractere inválido, componente vazio, > 64 chars |
| `UID_NON_CONFORMANT` | aviso | componente com zero à esquerda (ex.: o exemplo do contrato `…498.0000000001`). Não ambíguo: usado como está |
| `SOP_INSTANCE_UID_MISMATCH` | erro | `MediaStorageSOPInstanceUID` ≠ `SOPInstanceUID` (indício de arquivo adulterado) |
| `UID_REUSED` | erro | Study/Series/SOP UIDs repetidos entre si |
| `FILE_META_MISSING` / `TRANSFER_SYNTAX_MISSING` | aviso | cabeçalho de arquivo incompleto |
| `MODALITY_MISSING`, `PATIENT_ID_MISSING` | aviso | dado recomendado ausente (o matching vai exigir revisão) |
| `DATE_MALFORMED` | aviso | `StudyDate`/`PatientBirthDate` fora de `YYYYMMDD` |
| `IMAGE_DIMENSIONS_INCOMPLETE`, `NUMBER_OF_FRAMES_INVALID` | aviso | metadata de imagem inconsistente |

A mensagem nomeia o atributo e **nunca** o valor.

## 4. Metadata e PHI

| Grupo | Campos | Log | CLI padrão |
| --- | --- | --- | --- |
| `identifiers` | Study/Series/SOP Instance UID, SOP Class UID, Transfer Syntax, MediaStorage* | UIDs + SOP Class | ✔ |
| `series` / `instance` | SeriesNumber, Modality, Laterality, BodyPartExamined, InstanceNumber, ImageLaterality | só Modality | ✔ |
| `equipment` | Manufacturer, ManufacturerModelName, DeviceSerialNumber, StationName, SoftwareVersions | ✘ | ✔ |
| `image` | Rows, Columns, NumberOfFrames, PhotometricInterpretation, BitsAllocated, BitsStored | ✘ | ✔ |
| **`patient` (PHI)** | PatientID, IssuerOfPatientID, PatientName, PatientBirthDate, PatientSex, AccessionNumber | **nunca** | só com `--show-phi` |
| **`clinical_text`** | StudyDate, StudyTime, StudyDescription, SeriesDescription (texto livre pode ter PHI) | **nunca** | só com `--show-phi` |

Proteções:

- `PatientPhi`, `ClinicalText`, `PatientMatchingInput`, `DicomFile`: `repr()` mascarado.
- `DicomMetadata.log_fields()` é o único conjunto recomendado para logs: UIDs, modalidade, SHA-256.
- Filtro de redação nos logs troca por `[REDACTED]` as chaves `patient_*`, `birth_date`,
  `accession_number`, `*_description`, `dataset` etc.
- **Achado da sprint:** a validação de valores do próprio pydicom registra warnings e logs **com o
  valor inválido** (ex.: uma data de nascimento fora do padrão). O Gateway desliga essa validação
  na leitura (faz a sua sem ecoar valores) e isola o logger `pydicom`.
  Teste: `test_pydicom_never_leaks_phi_values_on_read`.
- Atributos ausentes nunca derrubam a leitura: viram `None` (`test_missing_optional_metadata_does_not_fail`).

## 5. CLI

```bash
python -m app.cli inspect-dicom exame.dcm            # texto, sem PHI
python -m app.cli inspect-dicom exame.dcm --json     # JSON, sem PHI
python -m app.cli inspect-dicom exame.dcm --show-phi # DEV: imprime PHI com aviso; recusado em staging/produção
python -m scripts.synthetic_dicom sample.dcm --frames 3   # fixture de UIDs fixos (testes 04B)

# Sprint 04C (Local Lab)
python -m app.cli generate-test-dicom sample.dcm [--frames N]            # UIDs novos, identidade fictícia
python -m app.cli generate-test-dicom t.dcm --uids-from sample.dcm --pixel-seed 7   # mesmo SOP, outro conteúdo
python -m app.cli ingest-dicom sample.dcm [--org-id UUID]   # 0 stored/duplicate · 2 inválido · 4 conflito · 5 storage
python -m app.cli show-study <study_id> [--org-id UUID] [--verify-storage]
python -m app.cli reconcile-imaging [--org-id UUID] [--older-than-minutes 15]
```

Código de saída: `0` válido (com ou sem avisos), `2` inválido, `3` `--show-phi` recusado.
`--show-phi` exige `OCULAR_ENV` explícito de desenvolvimento: sem a variável, vale a regra de
produção.

Exemplo (arquivo sintético):

```
validation          VALID
StudyInstanceUID    1.2.826.0.1.3680043.8.498.77.1
SeriesInstanceUID   1.2.826.0.1.3680043.8.498.77.1.2
SOPInstanceUID      1.2.826.0.1.3680043.8.498.77.1.2.3
SOPClassUID         1.2.840.10008.5.1.4.1.1.77.1.5.4
Modality            OPT
Manufacturer        SYNTHETIC-MANUFACTURER
Model               SYNTH-OCT-1
Dimensions (WxH)    4x4
Frames              3
SHA256              c0e18f0e48c9deed120adc973d28a293a73f93aa0ed8ef53e8ba4b0b5de99bb4
```

## 6. Study / Series / Instance

`build_imaging_graph(metadata, validation, organization_id, storage_key, sha256, size_bytes)`
recusa arquivos `INVALID` (`NotIngestable`) e devolve `StudyRecord`, `SeriesRecord` e
`InstanceRecord` (DTOs puros). `to_imaging_study_row` / `to_imaging_series_row` /
`to_imaging_instance_row` preparam as colunas de `imaging_studies` / `imaging_series` /
`imaging_instances` (tipos de `src/types/imaging.ts`), com `study_id`/`series_id` preenchidos na
persistência.

**Persistência (Sprint 04C).** `DicomIngestionService` grava essas linhas (migration
`0005_imaging_core`): `sha256`, `size_bytes`, `storage_provider`, `storage_bucket`,
`storage_status` (`pending`/`stored`) e `stored_at` são colunas próprias do Gateway (aditivas,
nulas para linhas do frontend); `storage_path` guarda a chave do objeto. Status inicial do estudo:
`unmatched` (`match_result = UNMATCHED`, `patient_id` nulo) — ou `matched` só com candidato único
por identificador confiável (§7). Série guarda `manufacturer`/`manufacturer_model_name` em
`metadata`. Unicidade por organização no banco: `imaging_studies_uid_uniq`,
`imaging_series_uid_uniq` (nova), `imaging_instances_sop_uniq`.

| Situação (mesmo `SOPInstanceUID`, mesma organização) | Resultado |
| --- | --- |
| mesmo SHA-256 | replay idempotente (`duplicated: true`), sem linhas/eventos/jobs novos |
| SHA-256 diferente ou linha legada sem checksum | `DICOM_INSTANCE_CONFLICT` (409), original intocado |
| `SeriesInstanceUID` de outro estudo | `DICOM_SERIES_CONFLICT` (409) |

Eventos (sem PHI, nunca duplicados em replay): `imaging.study.created`,
`imaging.series.created`, `imaging.instance.stored`, `processing.job.created`,
`imaging.instance.conflict`. `imaging.study.ready` **não** é emitido: sem sessão/contagem
esperada não há critério de "estudo completo" (fica para o fluxo connector + `complete`).
Job criado: `dicom_validation` com `entity_type = imaging_instance` (validação profunda pelo
worker futuro; o Gateway valida só o cabeçalho). Nenhum worker, IA, RetiSync ou preview roda.

## 7. Matching de paciente

`PatientMatchingInput.from_metadata()` normaliza (maiúsculas, sem acento, espaços colapsados) e
`decide_match(input, candidates)` aplica regras conservadoras:

| Situação | Resultado |
| --- | --- |
| sem PatientID | `UNMATCHED` (`no_trusted_identifier`) — **nome + nascimento nunca bastam** |
| PatientID (mesmo issuer) sem candidato | `UNMATCHED` |
| PatientID compartilhado por mais de um paciente | `CONFLICT` |
| candidato único, mas nascimento, sexo ou sobrenome divergem | `CONFLICT` |
| candidato único, sem divergência | `MATCHED` |
| mesmo PatientID de **outro** issuer | `UNMATCHED` |

Nenhuma associação automática é feita nesta sprint. `UNMATCHED` e `CONFLICT` vão para revisão
humana (fila `unmatched` do produto).

## 8. Fora do escopo desta sprint

pynetdicom (C-STORE SCP), Modality Worklist, DICOMweb, thumbnails/preview, OpenCV, RetiSync, IA,
GPU, SQS/EventBridge, endpoint de upload do connector, worker. (`S3StorageProvider` e a
persistência no Imaging Core foram entregues na Sprint 04C.)

## 9. Processamento de imagem e Viewer (Sprint 04E-A)

Depois que a instância vira `stored`, o job criado na mesma transação é consumido pelo
**imaging worker** (processo separado). Fluxo: classificação (`RENDERABLE_2D` / `MULTIFRAME` /
`DOCUMENT` / `UNSUPPORTED`) → render de um frame com as transformações DICOM → derivatives
WebP versionados em `imaging_derivatives` → Viewer API com URL assinada. O original nunca é
escrito. Detalhes:

- arquitetura, fila, lease, idempotência: [IMAGING_PROCESSING_ARCHITECTURE.md](IMAGING_PROCESSING_ARCHITECTURE.md)
- o que é renderizado e como: [DICOM_RENDERING_SUPPORT.md](DICOM_RENDERING_SUPPORT.md)
- contrato para o frontend: [VIEWER_API_CONTRACT.md](VIEWER_API_CONTRACT.md)
