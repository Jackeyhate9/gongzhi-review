# OCR Provider

`工智审图` now routes OCR through `src/gongzhi_review/ocr/`.

## Providers

| Provider | Purpose | bbox | Confidence | Default status |
| --- | --- | --- | --- | --- |
| `sidecar` | Reads `.ocr.json` or `.ocr.txt` beside uploaded drawings. | Yes for JSON sidecars | Yes when provided | Available |
| `windows-ocr` | Uses the Windows local OCR WinRT API for raster images and rendered PDF pages. | Yes | No | Available on supported Windows installations |
| `paddle` | Optional local traditional OCR through PaddleOCR. | Yes | Yes | Requires `pip install .[ocr]` or `requirements-ocr.txt` |
| `unlimited-ocr` | Experimental generated OCR/VLM adapter. | Not trusted by default | No | Requires external service |
| `vision` | Semantic fallback through a vision model. | No trusted bbox | No | Available as fallback only |
| `auto` | Sidecar, then PaddleOCR, then experimental providers. | Provider-dependent | Provider-dependent | Available |

## Schema

Every trusted OCR block uses:

```python
class OCRBlock(BaseModel):
    text: str
    bbox: list[float]
    confidence: float | None
    page: int
    source: Literal["pdf_native", "dxf_text", "sidecar", "paddle", "unlimited_ocr", "vision", "manual"]
    raw_output: dict | None
```

If a provider cannot produce trusted `bbox`, its output must not be used for geometric rule checks.

## Local test

```powershell
python scripts/test_ocr_providers.py
python scripts/test_ocr_providers.py --image data/real_format_sample/architecture_real_sample.png --providers sidecar,windows-ocr,paddle,unlimited-ocr,vision
```

Outputs:

- `artifacts/ocr_comparison.json`
- `artifacts/ocr_comparison.html`

The default pytest suite does not require PaddleOCR, Ollama, internet, GPU, or large model files.
