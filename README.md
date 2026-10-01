# ocular-core
Projeto do Ocular CORE

## Estrutura

| Caminho | Conteúdo | Autoridade |
| --- | --- | --- |
| `src/`, `index.html`, configs Vite/TS/Tailwind/ESLint, `supabase/functions/` | frontend (export do Readdy) | Readdy — sincronizado por export |
| `gateway/` | OCULAR Gateway (FastAPI), Viewer API, imaging worker, migrations | este repositório |
| `connector/` | OCULAR Connector (DICOM C-STORE, spool offline) | este repositório |
| `GATEWAY_API_CONTRACT.md`, `OCULAR_CONNECTOR_SPEC.md` | contratos de backend | este repositório (não restaurar as cópias do export) |

Frontend local: `npm install && npm run dev` (porta 3000). Variáveis públicas em `.env.example`;
valores locais em `.env` / `.env.local` (ignorados). Local Lab do backend:
[gateway/docs/LOCAL_LAB.md](gateway/docs/LOCAL_LAB.md).

## Dívidas arquiteturais registradas

- **Organização no frontend via Supabase (transitório).** `src/services/ocularApi.client.ts`
  consulta `org_members` no Supabase para decidir se envia `X-Organization-ID`. A autoridade
  de tenant continua no Gateway (`org_members` do OCULAR PostgreSQL). Com várias memberships no
  Supabase, o id enviado pode não existir no banco OCULAR (→ 403). Não mover autoridade de
  tenant para o Supabase; a solução definitiva depende do identity bridge.
- **Lateralidade `UNKNOWN` → `NA`** no mapper do frontend (`src/lib/ocularViewerMappers.ts`),
  isolada na fronteira; unificar o sentinela no domínio do frontend.
