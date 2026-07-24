# Acceptance status

Date: 2026-07-04

This file tracks the current state against the local OCR, Ollama, Unlimited-OCR, external drawing, UI, and regression requirements.

## Current result

`artifacts/acceptance_audit.json` currently reports `complete=true` with 9/9 checks passing:

- local AI/OCR audit documentation exists;
- OCR provider documentation exists;
- vision setup documentation exists;
- real local OCR provider produced blocks;
- public external drawing blind test artifacts exist;
- browser runtime evidence UI was verified;
- Ollama text and vision pipeline succeeded with `image_sent=true`;
- installed Ollama vision inventory reports vision-capable models;
- Unlimited-OCR compatibility is proven through Ollama image OCR.

## Evidence

| Requirement | Evidence |
| --- | --- |
| Audit current OCR/Ollama/VLM implementation | `docs/local-ai-ocr-audit.md` |
| OCR Provider abstraction | `src/gongzhi_review/ocr/` |
| Unified OCR block schema with source/raw output | `src/gongzhi_review/ocr/schemas.py` |
| PNG/JPG no longer relies only on sidecar OCR | `windows-ocr` in `artifacts/ocr_comparison.json`; `windows_ocr` parser in smoke-test real sample |
| Real local OCR provider | `src/gongzhi_review/ocr/windows_provider.py`; `tests/unit/test_windows_ocr_provider.py`; `artifacts/external_test/windows_ocr.json` |
| Optional PaddleOCR adapter with graceful fallback | `src/gongzhi_review/ocr/paddle_provider.py`; `artifacts/ocr_comparison.json` |
| Unlimited-OCR experimental adapter and no auto-download | `src/gongzhi_review/ocr/unlimited_ocr_provider.py`; `scripts/test_unlimited_ocr_compat.py`; `/api/ocr/unlimited/status`; manual file list in `docs/unlimited-ocr-local.md` |
| Unlimited-OCR image OCR through Ollama | `artifacts/unlimited_ocr_compat.json`; `artifacts/external_test/unlimited_ocr.json`; `UNLIMITED_OCR_OLLAMA_MODEL=unlimitedocrlocal:latest` |
| OCR UI status and provider switching | `frontend/src/main.tsx`; `/api/ocr/status`; `/api/ocr/settings` |
| Chinese localized industrial UI | `frontend/src/main.tsx`; `frontend/src/styles.css`; `README.md` |
| Acceptance status surfaced in UI/API | `frontend/src/main.tsx`; `/api/acceptance/status`; `artifacts/acceptance_audit.json` |
| Runtime evidence and model-boundary display | `frontend/src/main.tsx`; `artifacts/browser_verification.json` |
| External public drawing download with provenance | `data/external_test/download.json`; `data/external_test/sources.json` |
| External blind-test artifacts | `artifacts/external_test/report.html`, `source.json`, `download.json`, `windows_ocr.json`, `unlimited_ocr.json`, `merged_ocr.json`, `issues.json`, `comparison.md` |
| External drawing local text explanation | first external issue in `artifacts/external_test/issues.json` has `metadata.provider=ollama`, `model=qwen3.6-35b-ts:latest`, `modality=text` |
| External drawing local vision verification | first external issue evidence has `metadata.provider=ollama`, `model=moondream`, `modality=vision`, `fallback_used=false` |
| Ollama text model real call | `artifacts/ollama_test_report.json` |
| Ollama image payload actually sent | `artifacts/ollama_test_report.json` records `image_sent=true` |
| Ollama installed-model vision capability inventory | `artifacts/ollama_vision_inventory.json`; `/api/provider/vision/status` |
| No foreign drawing Chinese-code compliance conclusion | `docs/external-drawing-test.md`; report artifacts are metadata/OCR/manual-review oriented |
| Model weights and public PDF excluded from Git | `.gitignore` ignores `models/unlimited-ocr/`, `data/external_test/*.pdf`, and generated artifacts |
| Regression suite | `pytest`: 39 passed; `smoke_test`: passed; `npm run test`: passed; `npm run build`: passed; `npm run verify:browser`: passed |

## Known limits

- Unlimited-OCR remains experimental. It returned useful OCR with bbox-like coordinates in the current Ollama test, but it is not treated as a stable replacement for Windows OCR/Paddle/native PDF text.
- OpenAI-compatible llama.cpp service mode is implemented but not configured on this machine; current proof uses Ollama model `unlimitedocrlocal:latest`.
- External blind-test model calls are intentionally bounded: one representative issue is processed by local text and vision models, while the remaining issues keep deterministic rule evidence and manual-review-safe fallback. This proves the model chain without turning every low-confidence OCR block into a long-running 35B-model request.
