# Local AI and OCR audit

Date: 2026-07-04

This audit records the current evidence before extending the local OCR and Ollama pipeline. It is intentionally conservative: a capability is marked complete only when the current code or command output proves it.

## Current findings

| Item | Evidence | Status |
| --- | --- | --- |
| OCR adapter directory/interface | `src/gongzhi_review/ocr/` now contains `base.py`, `schemas.py`, `service.py`, `sidecar_provider.py`, `paddle_provider.py`, `unlimited_ocr_provider.py`, `vision_provider.py`, and `coordinate_mapper.py`. | In progress |
| Sidecar OCR usage paths | Upload parsing calls `OCRService().extract()` from `src/gongzhi_review/adapters.py`; the sidecar provider preserves previous `.ocr.json` and `.ocr.txt` behavior. | Present |
| PNG/JPG without sidecar | Raster files create a `pillow_image_metadata` object and route through `OCRService(auto)`. On this Windows host, `windows-ocr` returns real OCR blocks with bbox. If no OCR block is returned, the file is marked for manual review. | Real local OCR available |
| Ollama image sending | `src/gongzhi_review/ai/providers/ollama_provider.py` base64-encodes PNG/JPG/JPEG/WEBP images and sends them as `images` in the request body. | Implemented |
| Ollama endpoint | The provider calls `POST /api/generate` with `format=json`, not `/api/chat` and not the OpenAI-compatible API. | Confirmed |
| Separate text/vision settings | `ProviderSettings` has separate `text_provider`, `vision_provider`, `ollama_text_model`, and `ollama_vision_model`. | Present |
| Settings persistence | Provider settings persist to `artifacts/provider_settings.json`, with environment variables overriding stored values. | Present |
| OCR result schema | `OCRBlock` now includes `text`, `bbox`, `confidence`, `page`, `source`, and `raw_output`. | Implemented |
| AI verification override | Rules still produce formal issues deterministically; AI verification and explanations are attached as supporting metadata and do not create formal issues by themselves. | Boundary retained |
| Real provider call tests | Unit tests cover request-shape behavior. A live Ollama business-chain script still needs to be added and run. | Missing |
| External downloaded drawing import | No current public external drawing download or blind-test artifact exists. | Missing |
| Model logs proving real model use | `artifacts/provider_calls.jsonl` records provider calls. `artifacts/ollama_test_report.json` proves a live Ollama text request succeeded with `qwen3.6-35b-ts:latest`; it also proves an image payload was sent, but the selected model rejected image input. | Text proven; vision missing |

## Environment evidence

- `python -m pytest` passed: 26 tests.
- Ollama executable is available and the local service responded through `/api/tags`.
- `/api/tags` returned 15 models; first observed names included `Agents-a1:Q4`, `Qwythos-9B-Claude:latest`, `ornith-1.0-9b:Q8_0`, `qwen3.6:35b-ws`, and `qwen3.6-35b-ts:latest`.
- Traditional OCR package check:
  - `paddleocr`: not installed
  - `pytesseract`: not installed
  - `easyocr`: not installed
  - `cv2`: installed
  - `PIL`: installed
  - `fitz`: installed
  - `tesseract` command: not found
- Windows local OCR API is available with `zh-Hans-CN`.
- `windows-ocr` successfully recognized text from `data/real_format_sample/architecture_real_sample.png` and returned bbox blocks in `artifacts/ocr_comparison.json`.
- `windows-ocr` also rendered the external Rinker Hall PDF page to `artifacts/ocr_rendered/Rinker_001-page-1.png`, then produced real OCR blocks in `artifacts/external_test/windows_ocr.json` and merged blocks in `artifacts/external_test/merged_ocr.json`.
- Recognition is real local OCR but may introduce OCR errors on small English labels when using the Chinese recognizer.

## Risks and next work

1. PaddleOCR is still optional and not installed; Windows OCR is the currently proven local traditional OCR path.
2. `Unlimited-OCR-GGUF` is now proven compatible through the local Ollama model `unlimitedocrlocal:latest`; it remains experimental and must only provide trusted geometry when parsed bbox-like coordinates are present.
3. Ollama text and vision are proven with `qwen3.6-35b-ts:latest` and `moondream`; external blind-test runs intentionally bound live model calls to representative issues so local model verification remains reproducible.
4. Public external drawings and model weights must stay out of Git and remain provenance/hash-recorded local validation inputs.
