# Architecture

工智审图 MVP uses a small deterministic pipeline:

1. Drawing Intake identifies files and discipline metadata.
2. Object Extraction parses trusted demo metadata into unified engineering objects.
3. Rule Engine runs versioned `DEMO-RULE-*` checks.
4. Evidence Service attaches drawing references, object references, and bounding boxes.
5. Report Service renders HTML, PDF, and DOCX review reports from issue models only.
6. Web API exposes project, review, issue review, upload, drawing file, and report endpoints.
7. React + TypeScript + Vite frontend consumes the same API and is served by FastAPI after `npm run build`.
8. Project states are persisted as JSON files under `artifacts/projects`, with `artifacts/project_state.json` kept as the active project snapshot for compatibility.

No compliance conclusion is generated directly from free-form LLM output.
LLM providers are constrained behind schema-validated adapters: Mock, OpenAI-compatible chat completions, and Ollama generate. Remote provider errors, invalid JSON, missing keys, or schema failures fall back to Mock output and preserve the raw error in provider metadata. Deterministic rule findings are never modified by LLM output.

Upload adapters recognize PDF, PNG/JPG, SVG, DXF, IFC, and DWG. SVG files with embedded `gongzhi-demo-objects` metadata can produce real structured demo objects. PDF uses PyMuPDF text extraction, PNG/JPG uses Pillow metadata plus optional OCR sidecars, DXF uses ezdxf modelspace extraction, IFC runs basic data-quality checks, and DWG returns conversion guidance instead of blocking the flow.
