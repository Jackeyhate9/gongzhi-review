# Demo freeze checklist

Version: `0.1.0-competition`

## Before Recording

- [ ] `VERSION` is `0.1.0-competition`.
- [ ] `npm run build` has completed.
- [ ] `pytest` passes.
- [ ] `npm run test` passes.
- [ ] `python scripts/smoke_test.py` passes.
- [ ] `npm run verify:browser` passes.
- [ ] `python scripts/acceptance_audit.py` reports `complete=true`.
- [ ] `/api/system/self-check` is available.
- [ ] `/api/competition/demo/run` generates `artifacts/competition_demo`.
- [ ] External PDF exists locally but is ignored by Git.
- [ ] Model weights are ignored by Git and not included in release packaging.

## Required Runtime Evidence

- [ ] Windows OCR available or degraded with clear repair advice.
- [ ] Ollama service available or Mock fallback visible.
- [ ] `unlimitedocrlocal:latest` available or Windows OCR fallback visible.
- [ ] `qwen3.6-35b-ts:latest` available or template explanation fallback visible.
- [ ] `moondream` available or rule-only evidence fallback visible.
- [ ] Rule engine status shown as always running.
- [ ] Data location shown as local.

## Demo Path

- [ ] Show drawing source and hash.
- [ ] Import drawing.
- [ ] Show parsing process.
- [ ] Show Windows OCR.
- [ ] Show Unlimited-OCR.
- [ ] Show fused title block.
- [ ] Run rules.
- [ ] Show evidence slice.
- [ ] Show one Moondream verification.
- [ ] Show one Qwen explanation.
- [ ] Confirm an issue manually.
- [ ] Export report.

