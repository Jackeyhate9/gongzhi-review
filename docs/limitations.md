# Limitations

- Current parsing is optimized for synthetic SVG demo drawings with embedded metadata.
- PDF upload uses PyMuPDF text-block extraction.
- PNG/JPG upload records image dimensions and routes text/object recognition through the OCR Provider layer. If no provider returns trusted blocks, the result is marked for OCR/manual review instead of pretending recognition succeeded.
- DXF upload uses ezdxf to extract common modelspace entities such as LINE, TEXT, MTEXT, CIRCLE, INSERT, and LWPOLYLINE.
- IFC and DWG are recognized by upload adapters; IFC runs three demo data-quality checks, while detailed IFC extraction still requires IfcOpenShell.
- The rule library is a demo rule library, not a formal Chinese code library.
- Coordinates are demo drawing coordinates; real-world coordinate normalization remains limited.
- OCR defaults to `auto`. Sidecar still has priority; Windows OCR is used as the built-in local raster OCR fallback on supported Windows installations. PaddleOCR is optional and not installed by the default dependency set. Missing OCR dependencies must degrade cleanly.
- Windows OCR is available as a local traditional OCR fallback on supported Windows installations. It may misread small engineering text and does not return confidence scores.
- Unlimited-OCR-GGUF is experimental. It is not considered stable unless a real local image request succeeds and the result is recorded.
- Vision-model OCR fallback is semantic only unless trusted coordinates are returned; it must not be used for precise geometry checks.
- A successful Ollama `/api/tags` call proves service availability only. It does not prove text schema output, image input, or drawing-specific VLM behavior.
- Public external drawing downloads are local test inputs only. Downloaded PDFs and generated external-test artifacts must not be committed, redistributed, or used for training.
- DWG/RVT support is detection and future conversion guidance only.
- IFC upload runs three basic demo data-quality checks, but detailed IFC hierarchy and element counts require the optional IfcOpenShell adapter.
- DOCX reports are generated as OOXML and were opened through Windows Word COM in local verification; LibreOffice visual regression is not part of the MVP gate.
- All AI-assisted findings require professional human review before formal use.
