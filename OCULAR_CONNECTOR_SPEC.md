# OCULAR CONNECTOR — SPEC (fundação)

> Especificação do agente local. **Implementação v0.1 (Sprint 04D): [`connector/`](connector/README.md)**
> — C-ECHO/C-STORE SCP, spool durável, sync offline-first com o Gateway. Device discovery,
> folder watcher e heartbeat continuam planejados.

## Ocular Gateway ≠ Ocular Connector

- **Ocular Gateway** — serviço de ingestão (recebe, valida, normaliza, envia à nuvem).
- **Ocular Connector** — agente instalado **na rede da clínica**, próximo aos equipamentos.

## Arquitetura futura

```
Equipment
   │ (DICOM / arquivos / API local)
   ▼
Local Network
   ▼
OCULAR CONNECTOR (agente on-premises)
   │  TLS de saída (outbound only)
   ▼
OCULAR GATEWAY
   ▼
Clinical Core (Imaging Core)
```

## Responsabilidades planejadas

- **Device discovery** — descoberta de equipamentos na rede local.
- **Folder watcher** — monitoramento de pastas de exportação.
- **DICOM receiver** — recepção C-STORE local (nunca no navegador).
- **Fila local** — buffer durável de estudos antes do envio.
- **Retry** — reenvio com backoff em falha de rede.
- **Resiliência offline** — operar sem internet e sincronizar depois.
- **Conexão de saída segura** — apenas outbound (TLS), sem portas de entrada expostas.
- **Health heartbeat** — sinal periódico de saúde para o Ocular Cloud.
- **Logs** — trilha local auditável de recepção, envio e erros.

## Relação com o modelo de dados

O Connector apenas **empurra** payloads compatíveis com o contrato de ingestão
(`OCULAR_GATEWAY_ARCHITECTURE.md`). Nenhuma regra clínica vive no Connector; a
identificação de paciente e o matching acontecem no Imaging Core.