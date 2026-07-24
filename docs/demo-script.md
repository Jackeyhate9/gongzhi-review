# Demo Script

1. Run `npm run build`.
2. Start the web app with `python scripts/start_web.py`.
3. Open `http://127.0.0.1:8000`.
4. Click `载入演示` to load the synthetic industrial workshop project.
5. Click `真实样例` to exercise PDF, PNG sidecar OCR, and DXF parsing.
6. In `模型设置`, choose text and vision providers. Use `模型测试` to verify whether a real image was sent.
7. In `OCR 状态`, switch between `sidecar`, `paddle`, `unlimited-ocr`, `vision`, and `auto`.
8. Select an issue in the right panel and confirm that the drawing overlay, evidence snapshot, rule result, model explanation, and manual-review controls are visible.
9. Use `HTML 报告`, `PDF`, and `DOCX` to export reports.
10. Optional automated visual check: run `npm run verify:browser`; it saves `artifacts/browser-overlay.png`.

External blind-test demo:

```powershell
python scripts/download_external_test_drawing.py
python scripts/run_external_drawing_test.py
```

Then open `artifacts/external_test/report.html`.
