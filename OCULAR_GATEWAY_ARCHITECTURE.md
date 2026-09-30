# OCULAR GATEWAY — ARCHITECTURE

> Fronteira entre a rede da clínica e o Ocular Cloud. O Gateway definitivo é um
> serviço **Python/FastAPI externo** (planejado). Enquanto ele é desenvolvido, há um
> **adapter temporário e funcional em Readdy Backend Functions** que implementa o
> mesmo contrato HTTP para manter o produto operante. Ver `GATEWAY_FOUNDATION_STATUS.md`
> e `GATEWAY_API_CONTRACT.md`.

## Papel

O Ocular Gateway é o **serviço de ingestão** de imagem médica do Ocular. Ele recebe
dados locais, valida, normaliza e envia para a nuvem. **O navegador React nunca é um
servidor DICOM** — nenhuma operação C-STORE/DIMSE acontece no frontend.

## Arquitetura conceitual

```
EQUIPMENT (OCT / Retinografia / Angio / CV)
      │  DICOM · FILE · API
      ▼
OCULAR GATEWAY
      │  validação · normalização · hash · idempotência
      ▼
OCULAR CLOUD (Readdy Backend / Supabase)
      │
      ▼
IMAGING CORE (imaging_studies → series → instances → derivatives)
```

## Fluxo de ingestão

```
RECEIVED → VALIDATING → MATCHING → PROCESSING → READY
                                   ↘ UNMATCHED (revisão humana)
                                   ↘ ERROR
```
Estágios centralizados em `src/lib/imagingStatus.ts` (`INGESTION_PIPELINE`).

## Contrato conceitual de ingestão

O Gateway publicará em endpoints equivalentes aos abaixo (a implementação usa o
Readdy Backend; o contrato é o mesmo):

- `POST /imaging/studies`
- `POST /imaging/studies/{studyId}/series`
- `POST /imaging/series/{seriesId}/instances`

Payload (ver `buildIngestionPayloadExample()` em `src/lib/imagingContracts.ts`):

```json
{
  "source": "dicom",
  "studyInstanceUID": "1.2.826.0.1.3680043.8.498.000000",
  "accessionNumber": "ACC-2026-00001",
  "modality": "OCT",
  "studyDate": "2026-09-29T12:00:00Z",
  "device": { "manufacturer": "ZEISS", "model": "CIRRUS 6000", "stationName": "OCT-1" },
  "patient": { "id": "OC-000184", "name": "NOME PACIENTE", "birthDate": "1958-04-12", "sex": "F" },
  "metadata": {}
}
```

## Idempotência / duplicidade

- `StudyInstanceUID` único por organização (`imaging_studies_uid_uniq`).
- `SOPInstanceUID` único por organização (`imaging_instances_sop_uniq`).
- O serviço `createStudy`/`createInstance` não cria duplicado silenciosamente:
  retorna o registro existente.

## Segurança

- Todo dado de imagem carrega `organization_id` e está sob RLS por membership.
- Storage privado com URL assinada (`createSignedUrl`), nunca URL pública.
- Credenciais de integração (AE Title, IP, porta) nunca são expostas na interface.

## Implementação atual (Sprint 04A)

O contrato descrito acima já está **operante** através do adapter temporário:

- `gateway-connector-api` (Backend Function, M2M por Connector Token) — `/health/live`,
  `/health/ready`, `/api/v1/connectors/me`, `/api/v1/connectors/heartbeat`,
  `/api/v1/ingestion/sessions` (idempotente), `/api/v1/ingestion/sessions/{id}` e
  `/api/v1/ingestion/sessions/{id}/complete` (→ `processing_job`).
- `gateway-admin` (Backend Function, user JWT) — registro/revogação de connector e
  emissão/revogação de credencial, com resolução de organização server-side.

O **Ocular Gateway Python/FastAPI** deve reproduzir este mesmo contrato, permitindo a
migração sem alterar o frontend nem os conectores. Detalhes em `GATEWAY_API_CONTRACT.md`.