# 现场演示检查清单

## 演示前 30 分钟

- 确认 `ollama list` 能看到 `unlimitedocrlocal:latest`、`qwen3.6-35b-ts:latest`、`moondream`。
- 确认 `models/unlimited-ocr/` 下存在 GGUF 和 mmproj 文件。
- 执行 `python scripts/acceptance_audit.py`。
- 执行 `npm run build`。
- 打开 `artifacts/competition_demo/comparison.html` 和 `final_report.html` 确认可读。

## 启动检查

- 双击 `dist/launcher/GongzhiReviewLauncher.exe`。
- 确认启动器日志显示后端健康。
- 点击“系统自检”，确认不可用项不阻断系统启动。
- 确认顶部状态显示：定位 OCR、文档理解、视觉核验、文本解释、规则引擎、数据位置。

## 演示流程

- 点击“进入比赛演示”。
- 展示图纸来源和 Hash。
- 展示 Windows OCR。
- 展示 Unlimited-OCR。
- 展示融合标题栏和 OCR 对比页。
- 展示规则问题和证据切片。
- 展示 Moondream 核验。
- 展示 Qwen 解释。
- 执行人工确认。
- 导出 HTML/PDF/DOCX 报告。

## 降级预案

- Unlimited-OCR 不可用：说明系统自动使用 Windows OCR。
- Moondream 不可用：说明视觉核验降级为规则证据。
- Qwen 不可用：说明解释降级为模板解释。
- Ollama 不可用：说明系统使用 Mock 作为演示占位，但不会冒充真实模型结果。
- 规则引擎始终运行，正式问题仍可展示。

## 禁止事项

- 不现场下载大型模型。
- 不把外部图纸拷入发布包。
- 不把 GGUF 或 Ollama 缓存打包进 EXE。
- 不宣称系统完全替代人工审图。
