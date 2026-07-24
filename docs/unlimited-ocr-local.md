# Unlimited-OCR-GGUF local notes

Target repository: `sahilchachra/Unlimited-OCR-GGUF`

Hugging Face page:

```text
https://huggingface.co/sahilchachra/Unlimited-OCR-GGUF/tree/main
```

This is an experimental OCR/VLM path. It must not replace traditional local OCR until image input, OCR quality, and grounding behavior are proven in the local environment.

## Important constraints

- Do not commit model weights.
- Do not auto-download multi-GB files from application startup or project scripts.
- Do not treat Markdown-only output as geometry evidence.
- If no trusted coordinates are returned, mark `usable_for_geometry=false`.
- Keep raw model output in debug artifacts.

## Manual download

Manually download these two files from Hugging Face:

- `Unlimited-OCR-Q4_K_M.gguf`: 1,950,326,784 bytes (1.82 GiB / 1.95 GB)
- `mmproj-Unlimited-OCR-F16.gguf`: 811,876,448 bytes (0.76 GiB / 0.81 GB)

Expected total: 2,762,203,232 bytes (2.57 GiB / 2.76 GB).

Recommended free disk before download: at least 5.15 GiB, giving room for browser/cache/resume overhead.

Put both files here:

```text
models/unlimited-ocr/
```

Expected final layout:

```text
models/unlimited-ocr/Unlimited-OCR-Q4_K_M.gguf
models/unlimited-ocr/mmproj-Unlimited-OCR-F16.gguf
```

Important: the compatibility checker expects the language model filename to be `Unlimited-OCR-Q4_K_M.gguf`.

Rollback:

```powershell
Remove-Item -Recurse -Force models/unlimited-ocr
python scripts/test_unlimited_ocr_compat.py
```

The compatibility report should return to `local_files.complete=false` after rollback.

## Ollama experiment

Ollama may support the hosted model reference:

```powershell
ollama run hf.co/sahilchachra/Unlimited-OCR-GGUF:Q4_K_M
```

This alone is not enough. A real image request must succeed before marking Ollama compatibility as true.

For this Windows workstation, the manually downloaded files were imported into Ollama as `unlimitedocrlocal:latest` with:

```text
models/unlimited-ocr/Modelfile
```

Expected Modelfile shape:

```text
FROM ./Unlimited-OCR-Q4_K_M.gguf
FROM ./mmproj-Unlimited-OCR-F16.gguf
PARAMETER temperature 0
```

Create or refresh the local Ollama model:

```powershell
ollama create unlimitedocrlocal -f models\unlimited-ocr\Modelfile
ollama show unlimitedocrlocal
```

Use it from the project scripts/provider:

```powershell
$env:UNLIMITED_OCR_OLLAMA_MODEL="unlimitedocrlocal:latest"
python scripts/test_unlimited_ocr_compat.py
python scripts/test_ocr_providers.py --providers unlimited-ocr
```

Observed local compatibility note: `<|grounding|>Convert the document to markdown.` can return an empty response through Ollama for this model, while `<|grounding|>OCR this image.` returns recognized text and bbox-like coordinates. The compatibility checker records both attempts instead of hiding the empty-response behavior.

## Dedicated llama.cpp service

Some DeepSeek-OCR style GGUF conversions require a specific multimodal branch and projector support. A typical command shape is:

```powershell
llama-mtmd-cli ^
  -m models/unlimited-ocr/Unlimited-OCR-Q4_K_M.gguf ^
  --mmproj models/unlimited-ocr/mmproj-Unlimited-OCR-F16.gguf ^
  --image document.png ^
  -p "<|grounding|>Convert the document to markdown." ^
  --temp 0
```

If this fails, keep the provider disabled and continue with sidecar/Paddle/native PDF/DXF paths.

## Compatibility test

After manual download or service startup:

```powershell
python scripts/test_unlimited_ocr_compat.py
```

The script writes `artifacts/unlimited_ocr_compat.json` and checks:

- whether the Ollama model `hf.co/sahilchachra/Unlimited-OCR-GGUF:Q4_K_M` is already present;
- whether local `models/unlimited-ocr/*.gguf` files exist;
- whether `UNLIMITED_OCR_BASE_URL` points to an OpenAI-compatible service;
- whether a real image request succeeds.

It does not pull or download model weights.

## Application adapter behavior

The application provider `src/gongzhi_review/ocr/unlimited_ocr_provider.py` can call a configured OpenAI-compatible service:

```env
UNLIMITED_OCR_BASE_URL=http://127.0.0.1:8080/v1
UNLIMITED_OCR_MODEL=Unlimited-OCR-Q4_K_M
UNLIMITED_OCR_API_KEY=
```

It sends a real image data URL to `/chat/completions` with temperature `0`.

It can also call an Ollama-imported local model when `UNLIMITED_OCR_OLLAMA_MODEL` is set. In that mode it sends a real image payload to `/api/generate`.

Safety behavior:

- If output is Markdown/text only, the provider records warnings and returns no trusted OCR blocks.
- If explicit bbox/grounding can be parsed, it returns `OCRBlock(source="unlimited_ocr")`.
- It never invents bbox coordinates.
- It remains `supports_bbox=false` unless usable grounded blocks are parsed.
