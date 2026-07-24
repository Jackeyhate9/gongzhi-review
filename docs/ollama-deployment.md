# Ollama deployment

The application supports separate text and vision providers. Ollama is preferred for local deployment, but the app must still run with `mock` fallback.

## Environment

```env
TEXT_PROVIDER=ollama
TEXT_BASE_URL=http://127.0.0.1:11434
TEXT_MODEL=
TEXT_TIMEOUT_SECONDS=180
TEXT_MAX_RETRIES=1

VISION_PROVIDER=ollama
VISION_BASE_URL=http://127.0.0.1:11434
VISION_MODEL=
VISION_TIMEOUT_SECONDS=240
VISION_MAX_RETRIES=1
VISION_MAX_IMAGE_EDGE=2048
```

The current provider implementation calls Ollama `POST /api/generate`. For vision calls it sends base64 image data in the `images` field. A successful `/api/tags` response proves the service is online, but does not prove that image input works.

## Live test

Set model names first, then run:

```powershell
$env:TEXT_MODEL="your-text-model"
$env:VISION_MODEL="your-vision-model"
python scripts/test_ollama_pipeline.py
```

Output:

- `artifacts/ollama_test_report.json`

The report records the service URL, selected models, whether an image was actually sent, response snippets, elapsed time, and errors.
