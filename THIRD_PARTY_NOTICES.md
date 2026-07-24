# Third Party Notices

No third-party source code or datasets are copied into this repository.

Runtime dependencies are declared in `pyproject.toml`; their licenses must be reviewed before production redistribution.

Optional OCR and model integrations:

- PaddleOCR may be installed by the user through `requirements-ocr.txt` or `pip install .[ocr]`.
- Unlimited-OCR-GGUF model files are third-party model artifacts and must remain outside Git under `models/unlimited-ocr/`. The documented Q4_K_M pair is approximately 2.57 GiB total and must be downloaded only after explicit user confirmation.
- Public external construction drawings downloaded for blind tests are local validation inputs only and are not redistributed by this project.
