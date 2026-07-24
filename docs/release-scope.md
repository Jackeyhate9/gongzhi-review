# Release scope

Version: `0.1.0-competition`

This release freezes the current technical MVP into a stable competition demo. The focus is projection, replayability, local execution evidence, and graceful degradation.

## In Scope

- Drawing formats: PDF, PNG/JPG, DXF.
- Disciplines: architecture, structure, electrical.
- OCR: Windows OCR as the proven local OCR path.
- Experimental OCR/VLM: Unlimited-OCR through `unlimitedocrlocal:latest`.
- Text model: Qwen local model `qwen3.6-35b-ts:latest`.
- Vision model: Moondream local model.
- Issue generation: deterministic rules and geometry/text evidence only.
- Human review: confirm, reject, false-positive marking.
- Reports: HTML, PDF, DOCX.
- External blind-test replay from already downloaded public PDF.
- System self-check and desktop launcher.

## Out of Scope

- More disciplines.
- More large model families.
- Complex BIM authoring or model editing.
- Full formal national-code database.
- Multi-tenant SaaS, accounts, billing, permissions.
- Automatic drawing modification.
- Automatic model download or bundling model weights.

## Degradation Contract

- Unlimited-OCR failure -> Windows OCR.
- Moondream failure -> deterministic rule evidence only.
- Qwen failure -> template explanation.
- Ollama failure -> Mock provider.
- Rule engine always runs.

## Distribution Boundary

The EXE and release package must not include:

- Unlimited-OCR GGUF files.
- Qwen or Moondream model weights.
- Ollama model cache.
- External public test PDF.
- Generated blind-test artifacts unless explicitly provided as a local evidence bundle.

