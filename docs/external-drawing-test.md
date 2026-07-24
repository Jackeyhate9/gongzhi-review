# External drawing blind test

External public drawings are used only for local technical validation. They are not redistributed, committed, packaged, or used for training.

## Download

```powershell
python scripts/download_external_test_drawing.py
```

The script reads the public source page, selects one PDF link, validates that the result is a PDF, records content type, byte size, timestamp, actual file URL, and SHA-256, and stores the file under:

```text
data/external_test/
```

This directory's PDF files are ignored by Git.

## Run blind test

```powershell
python scripts/run_external_drawing_test.py
```

Outputs are written under:

```text
artifacts/external_test/
```

The test must not use demo `expected_issues`, hand-written sidecar OCR, hard-coded sheet answers, or Chinese-code compliance conclusions for foreign drawings. It may check metadata completeness, title block extraction, OCR availability, discipline classification, and manual review candidates.
