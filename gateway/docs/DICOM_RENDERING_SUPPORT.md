# OCULAR — Matriz de suporte de renderização DICOM (pipeline `ocular-imaging` v1, renderer v1)

> Os derivatives (THUMBNAIL, PREVIEW) servem **apenas para visualização**. Eles não substituem o
> DICOM original para interpretação diagnóstica. O original nunca é alterado.

Regra geral: **conservador**. O que não está nesta matriz recebe `UNSUPPORTED`, com código
técnico, e nenhuma imagem é gerada. O worker não quebra e não inventa pixels.

## 1. Classificação (antes de tocar nos pixels)

| Resultado | Quando | Derivatives |
| --- | --- | --- |
| `DOCUMENT` | SOP Class `1.2.840.10008.5.1.4.1.1.104.*` (PDF/CDA encapsulado) ou `88.*` (Structured Report) | nenhum (status `UNSUPPORTED`, `DOCUMENT_NOT_RENDERED`) |
| `UNSUPPORTED` | qualquer critério abaixo falha | nenhum |
| `MULTIFRAME` | renderizável e `NumberOfFrames > 1` | 1 frame representativo + FrameManifest |
| `RENDERABLE_2D` | renderizável, 1 frame | frame 0 |

Critérios para ser renderizável (todos):

| Critério | Aceito | Código se falhar |
| --- | --- | --- |
| PixelData presente | `PixelData` (Float/DoubleFloat não) | `NO_PIXEL_DATA` / `FLOAT_PIXEL_DATA_NOT_SUPPORTED` |
| SOP Class | allowlist §2 | `SOP_CLASS_NOT_SUPPORTED` |
| Rows/Columns | > 0 | `IMAGE_DIMENSIONS_INVALID` |
| PhotometricInterpretation | `MONOCHROME1`, `MONOCHROME2`, `RGB`, `YBR_FULL`, `YBR_FULL_422` | `PHOTOMETRIC_NOT_SUPPORTED` (ex.: `PALETTE COLOR`) |
| SamplesPerPixel / BitsAllocated | mono: 1 / 8 ou 16 · cor: 3 / 8 | `PIXEL_FORMAT_NOT_SUPPORTED` |
| Transfer Syntax | decoder **instalado** (consulta `pydicom` em tempo de execução) | `TRANSFER_SYNTAX_NOT_DECODABLE` |

Falhas durante a decodificação (dados truncados, codec que recusa o conteúdo) resultam em
`FAILED` com `DECODE_FAILED`, sem derivative. Arquivo ilegível resulta em `NOT_DICOM` /
`DICOM_UNPARSABLE`. Original divergente do SHA-256 registrado resulta em
`SOURCE_CHECKSUM_MISMATCH`, e nada é renderizado.

## 2. SOP Classes renderizáveis (allowlist)

| SOP Class | UID |
| --- | --- |
| Ophthalmic Photography 8 Bit / 16 Bit | `…77.1.5.1` / `…77.1.5.2` |
| Ophthalmic Tomography (OCT) | `…77.1.5.4` |
| Wide Field OP Stereographic Projection | `…77.1.5.5` |
| Ophthalmic OCT En Face | `…77.1.5.7` |
| VL Photographic | `…77.1.4` |
| Secondary Capture; Multi-frame Grayscale Byte/Word SC; Multi-frame True Color SC | `…7`, `…7.2`, `…7.3`, `…7.4` |
| CR, DX (For Presentation), CT, MR (single-frame clássicos) | `…1`, `…1.1`, `…2`, `…4` |

Fora da v1 (→ `UNSUPPORTED`): OCT B-scan Volume Analysis (`77.1.5.8`), Wide Field OP 3D
Coordinates (`77.1.5.6`), Thickness Map (`81.1`), Corneal Topography Map (`82.1`), medidas
(`78.*`, `80.1` — sem pixels), Enhanced CT/MR, ultrassom, segmentações, RT, presentation states.
Essas SOP Classes exigem mapeamentos de cor, coordenadas ou volumes que a v1 não implementa.

## 3. Transfer syntaxes (ambiente atual: pydicom 3 + NumPy + Pillow)

| Transfer syntax | Suporte | Decoder |
| --- | --- | --- |
| Implicit / Explicit VR Little Endian, Explicit VR Big Endian, Deflated | ✔ | nativo (pydicom/NumPy) |
| RLE Lossless | ✔ (testado) | nativo |
| JPEG Baseline (8 bit) | ✔ (testado, YBR_FULL_422 → RGB) | Pillow |
| JPEG Extended (12 bit) | detectado como disponível; **não testado** — conteúdo 12-bit pode falhar → `DECODE_FAILED` | Pillow |
| JPEG 2000 / JPEG 2000 Lossless | detectado como disponível; **não testado** | Pillow (OpenJPEG) |
| JPEG-LS, JPEG Lossless (Process 14), HTJ2K | ✘ → `TRANSFER_SYNTAX_NOT_DECODABLE` (testado) | precisariam de `pylibjpeg-libjpeg`/`pyjpegls`/`pylibjpeg-openjpeg` ou GDCM |

Muitos OCT/retinógrafos exportam JPEG Lossless ou JPEG-LS. O suporte entra instalando o plugin
correspondente na imagem do worker. A classificação passa a aceitar automaticamente, porque
consulta `get_decoder(ts).is_available`. Isso deve vir junto de um teste com arquivo real do
fabricante (anonimizado) e um bump de `RENDERER_VERSION` se o resultado mudar.

## 4. Transformações aplicadas (escala de cinza)

Na ordem do padrão (PS3.3 C.11), para **um** frame:

1. **Modality LUT**: `RescaleSlope`/`RescaleIntercept` (top-level ou functional group *Pixel
   Value Transformation* do frame) ou *Modality LUT Sequence*.
2. **VOI**:
   - `WindowCenter`/`WindowWidth` (primeiro par; top-level ou *Frame VOI LUT* do frame), com
     `VOILUTFunction` `LINEAR` (padrão), `LINEAR_EXACT` ou `SIGMOID`. Outra função resulta em
     `VOI_LUT_FUNCTION_NOT_SUPPORTED`;
   - senão, *VOI LUT Sequence* (primeiro LUT);
   - senão, sem VOI no objeto:
     - 8 bits sem rescale: **identidade**;
     - caso contrário: **faixa real dos dados do frame** (`data_range`) → status `WARNING`
       (`VOI_NOT_SPECIFIED_DATA_RANGE_USED`).
3. `MONOCHROME1` → invertido.

Cor: decodificação pelo pydicom, com `PlanarConfiguration` tratado e YBR → RGB. Sem janela.
Pixels não quadrados (`PixelAspectRatio` ≠ 1:1) **não** são corrigidos e geram `WARNING`
`NON_SQUARE_PIXELS_NOT_CORRECTED`.

Os parâmetros usados (janela, rescale, estratégia de VOI, inversão, frame) ficam gravados em
`imaging_derivatives.rendering_params`.

## 5. Saída

| Derivative | Tamanho máx. (lado maior) | Formato | Qualidade |
| --- | --- | --- | --- |
| THUMBNAIL | `IMAGING_THUMBNAIL_MAX_DIMENSION` = 256 | WebP (RGB) | `IMAGING_THUMBNAIL_QUALITY` = 80 |
| PREVIEW | `IMAGING_PREVIEW_MAX_DIMENSION` = 1024 | WebP (RGB) | `IMAGING_PREVIEW_QUALITY` = 90 |

- Proporção preservada.
- **Nunca há upscale**: imagens menores que o limite mantêm o tamanho original.
- Reamostragem LANCZOS.
- WebP tem suporte nativo nos navegadores atuais e é ~30% menor que JPEG na mesma qualidade.
- Para tons de cinza, o WebP é gravado em RGB (o formato não tem modo L): o arquivo fica maior,
  mas sem perda de informação de visualização.
- `VIEWER` (tiles/alta resolução), `FRAME` e `MANIFEST` existem no contrato e ainda não são
  gerados.

## 6. Multiframe

- `FrameManifest`, gravado em `imaging_instances.processing_metadata.frame_manifest` e exposto
  pela API:
  - `frame_count`;
  - `frame_indexes: {start: 0, stop: N}` (intervalo, sem listar centenas de índices);
  - `representative_frame_index = floor(N/2)`;
  - `strategy: "middle_frame"`;
  - `pipeline_version`.
- **Estratégia técnica de visualização.** O frame central não representa clinicamente o exame
  (num OCT volumétrico, a fóvea pode estar em outro B-scan).
- Só esse frame é decodificado; nenhum frame é extraído antecipadamente.

## 7. Normalizações (não dependem de fabricante nem de nome de arquivo)

**Modalidade clínica:** SOP Class primeiro, depois o código `Modality`.

| Clínica | Regra |
| --- | --- |
| OCT | `OPT`; SOP OCT (`77.1.5.4`, `.7`, `.8`), Thickness Map `81.1` |
| FUNDUS | `OP`; SOP OP 8/16 bit, Wide Field (`77.1.5.1/.2/.5/.6`). **Premissa:** "Ophthalmic Photography" é tratada como retinografia; fotos de segmento anterior/externas cairão aqui também (débito) |
| VISUAL_FIELD | `OPV`; SOP `80.1` |
| TOPOGRAPHY | SOP Corneal Topography Map `82.1` |
| BIOMETRY | `OAM`, `IOL`; SOP `78.7`, `78.8` |
| DOCUMENT | `DOC`; SOP `104.*` |
| TOMOGRAPHY, ANGIOGRAPHY | **reservadas**: nenhuma regra DICOM as identifica com segurança (Scheimpflug e angiografia costumam vir como OP/OT) |
| UNKNOWN | todo o resto (OT, SC genérico, CT…) |

**Lateralidade:**
- Fontes, nessa ordem: `ImageLaterality`, depois `Laterality` da instância/série.
- `R` → OD · `L` → OS · `B` → OU · `U`, outros valores ou ausência → UNKNOWN.
- Nunca vem do nome do arquivo.
