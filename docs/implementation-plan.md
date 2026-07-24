# Implementation Plan

## Phase 0: 仓库和许可证审计

Status: completed

- 初始状态为空 Git 仓库。
- 已补 `README.md`、`LICENSE`、`THIRD_PARTY_NOTICES.md`。
- 未复制第三方源码，依赖和参考项目记录在 `docs/open-source-audit.md`。

## Phase 1: 基础项目和统一数据模型

Status: completed

- Python 包位于 `src/gongzhi_review`。
- 已定义 Drawing、EngineeringObject、Issue、Evidence、RuleDefinition、ProjectState。
- FastAPI 后端、脚本入口和报告生成服务已接通。

## Phase 2: 演示数据生成

Status: completed

- 已生成建筑、结构、电气三张可控 SVG Demo 图纸。
- 已生成 `project_manifest.json` 和 `expected_issues.json`。
- Demo 图纸包含 8 个必检问题。

## Phase 3: PDF/图片/DXF/IFC 解析

Status: completed for MVP adapter scope

- SVG Demo 元数据可解析为真实结构化工程对象。
- PDF、PNG/JPG、DXF、IFC 可上传并进入统一对象模型。
- PDF 使用 PyMuPDF 提取文本块。
- PNG/JPG 使用 Pillow 读取图像尺寸，并支持 `.ocr.json` / `.ocr.txt` 侧车 OCR。
- DXF 使用 ezdxf 提取常见 modelspace 实体。
- DWG 可识别并给出转换提示，不阻塞 MVP。
- IFC 上传会运行 3 条基础数据质量检查。
- 内置 OCR 模型、DXF 图层标准化和 IfcOpenShell 深度解析仍是后续增强项。

## Phase 4: 规则引擎

Status: completed

- 规则位于 `rules/demo/rules.json`。
- 已实现 20 条 `DEMO-RULE-*` 可执行演示规则。
- 规则均标记为演示规则，非正式规范条文。

## Phase 5: 跨专业协调

Status: completed

- 已覆盖建筑-结构轴网、洞口、柱门冲突。
- 已覆盖建筑-电气门开启范围与设备冲突、设备编号/型号问题。
- 已覆盖结构-电气对象冲突和跨专业标高不一致。

## Phase 6: 问题证据和查看器

Status: completed

- 每个正式问题包含图纸引用、对象引用、bbox 和 evidence。
- Web 工作台支持点击问题后查看定位数据、证据，并在 SVG 图纸上叠加问题 bbox。

## Phase 7: 人工复核和报告

Status: completed

- 支持 pending、confirmed、rejected、false_positive。
- HTML、PDF、DOCX 报告由统一 Issue 模型生成。
- 项目列表、空项目创建、上传项目和内置 Demo 项目均可持久化为独立项目状态。

## Phase 8: Agent 与 LLM Provider

Status: completed

- 默认 Mock Provider，无 API Key 可运行。
- 确定性规则结果不依赖 LLM。
- 已实现 Mock、OpenAI-compatible、Ollama Provider。
- Provider 输出使用 Pydantic schema 校验，缺少凭证、远程错误或 JSON 解析失败时自动降级到 Mock，并保留 raw_error。
- Web API 暴露 `/api/provider`，前端显示当前 Provider。

## Phase 9: 测试与烟测

Status: completed

- `python scripts/run_demo.py`
- `python scripts/smoke_test.py`
- `python -m pytest`
- `npm run test`
- `npm run build`

## Phase 10: 参赛交付文档

Status: completed for MVP

- 已补齐目标要求的核心文档。
- 已补 React + TypeScript + Vite 前端和生产构建。
- 已生成 HTML/PDF/DOCX 示例审图报告与 smoke 报告。

## Latest Verification

- `python scripts/run_demo.py`: passed; 3 drawings, 31 objects, 20 rules, 12 demo issues.
- `python scripts/smoke_test.py`: passed; 8/8 required issues detected, precision 1.0, recall 1.0, core API checks passed, PDF/image/OCR-sidecar/DXF/IFC upload checks passed.
- `python -m pytest`: passed; 22 tests.
- `npm run test`: passed.
- `npm run build`: passed.
- `npm run verify:browser`: passed; selected demo issue bbox overlay rendered and screenshot saved to `artifacts/browser-overlay.png`.
- `LLM_PROVIDER=openai` without API key: smoke passed with effective `provider=mock`, configured `provider=openai`, and schema-validated fallback.
- Word COM DOCX verification: passed; `artifacts/demo_report.docx` opened read-only, 75 paragraphs detected, title present.
- Dataset audit: completed for listed Hugging Face candidates; no external dataset bundled, downloaded, redistributed, or used for training.
- Fresh Python venv: `pip install -e ".[dev]"`, demo, smoke, and pytest passed.
- Node clean install path: `npm ci`, `npm run test`, and `npm run build` passed.
