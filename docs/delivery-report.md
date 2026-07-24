# Delivery Report

## 1. 最终状态

- MVP 状态：阶段性可演示 MVP 已完成；真实生产级解析能力仍按限制说明处理。
- 当前版本：0.1.0
- 启动命令：`python scripts/start_web.py`
- 演示入口：`http://127.0.0.1:8000/`
- 离线演示命令：`python scripts/run_demo.py`
- 烟测命令：`python scripts/smoke_test.py`
- 全新 Python venv 验证：`python -m pip install -e ".[dev]"` 后运行 demo、smoke、pytest 通过。

## 2. 已实现能力

- 输入格式：PDF、PNG/JPG、SVG、DXF、IFC、DWG 检测。
- 图纸解析：内置 SVG Demo 元数据解析；PDF 使用 PyMuPDF 提取文本块；PNG/JPG 使用 Pillow 读取页面尺寸并支持 `.ocr.json/.ocr.txt` 侧车 OCR；DXF 使用 ezdxf 提取常见 modelspace 实体；IFC/DWG 通过 Adapter 降级为结构化人工复核对象。
- 专业识别：按文件名自动识别建筑、结构、电气，也支持上传时手动指定。
- 对象提取：Demo 图纸提取轴网、墙、柱、门、洞口、设备、房间、文本。
- 规则数量：20 条 `DEMO-RULE-*` 演示规则。
- 跨专业检查：建筑-结构、建筑-电气、结构-电气均已覆盖。
- 问题定位：每个正式问题包含 drawing refs、object refs、bbox 和 evidence。
- 图纸框选：审查工作台在 SVG 图纸上叠加选中问题 bbox，并通过 Playwright 截图脚本验证。
- 人工复核：支持 pending、confirmed、rejected、false_positive。
- 项目管理：支持项目列表、空项目创建、上传项目和内置 Demo 项目并存。
- 报告导出：生成 HTML、PDF、DOCX 审图报告；PDF 支持 Windows CJK 字体嵌入和子集化压缩，DOCX 使用标准 OOXML 包结构生成。
- LLM 模式：支持 Mock、OpenAI-compatible、Ollama Provider；默认 Mock，无 API Key 可完整运行。远程 Provider 输出经 Pydantic schema 校验，失败时降级到 Mock 并保留 raw_error；`/api/provider` 会区分 configured provider 与实际生效 provider。

## 3. Demo 检测结果

- 预期问题数：8
- 实际检出数：12
- 必检漏检：0
- 精确率：1.0
- 召回率：1.0
- 未通过项：无

## 4. 测试结果

- 后端单元/集成/E2E：`python -m pytest`，22 passed。
- 烟测：`python scripts/smoke_test.py`，通过。
- 前端类型检查：`npm run test`，通过。
- 前端构建：`npm run build`，通过。
- 浏览器视觉验证：`npm run verify:browser`，通过，输出 `artifacts/browser-overlay.png`。
- DOCX 打开验证：Windows Word COM 隐藏打开 `artifacts/demo_report.docx` 成功，读取 75 个段落，标题 `Gongzhi Review` 存在。
- 全新安装路径：临时 Python venv 中 `pip install -e ".[dev]"`、`python scripts/run_demo.py`、`python scripts/smoke_test.py`、`python -m pytest` 均通过；Node 侧 `npm ci`、`npm run test`、`npm run build` 通过。
- 核心 API：首页、Provider 状态、Demo 加载、项目列表、项目 API、图纸文件、人工复核、HTML/PDF/DOCX 报告导出、PDF 上传、图片上传、侧车 OCR 上传、DXF 上传、IFC 上传均通过烟测。
- Provider 降级验证：`LLM_PROVIDER=openai` 且无 API Key 时 smoke 通过，`/api/provider` 返回 `provider=mock`、`configured_provider=openai`、`fallback_used=true`。

## 5. 开源与许可证

- 未复制第三方源码。
- FastAPI、Pydantic、Jinja2、React、Vite、TypeScript、PyMuPDF、Pillow、ezdxf 作为依赖使用。
- 许可证和第三方说明见 `LICENSE`、`THIRD_PARTY_NOTICES.md`、`docs/open-source-audit.md`。
- PyMuPDF 为 AGPL/commercial 双许可，发布或商业化前需要人工确认合规路径。

## 6. 数据集

- 实际采用数据：项目本地程序化合成 Demo 图纸。
- 外部数据集：未下载、未打包、未用于训练。
- 数据集候选调研记录见 `docs/dataset-audit.md`。

## 7. 已知限制

- 真实工业图纸泛化能力未验证。
- OCR 当前为可替换 Adapter，支持侧车 OCR 文件；尚未内置 PaddleOCR/EasyOCR/Tesseract 模型。
- DOCX 已做结构化生成、ZIP/XML 校验和 Windows Word COM 打开验证；尚未做 LibreOffice 视觉渲染回归。
- DXF 已支持轻量实体提取，但图层标准差异未做生产级兼容。
- IFC 已识别并运行 3 条基础检查，但详细层级和构件统计需接入 IfcOpenShell。
- 坐标对齐仍基于 Demo 坐标体系。
- 规范库仍为 Demo 规则，非正式国家规范条文。
- DWG/RVT 不做原生解析，DWG 仅检测并提示转换。
- 正式应用仍需专业人员复核。

## 8. 下一阶段建议

1. 接入 PaddleOCR/EasyOCR/Tesseract 中的一种作为本地 OCR 实现。
2. 接入 IfcOpenShell，补项目/建筑/楼层/构件数量真实统计。
3. 建立规则 authoring UI 和规则版本审计流程。
4. 补 Playwright 浏览器端截图验证和 DOCX 视觉渲染回归。
5. 引入更多真实脱敏工业图纸样本，建立人工标注评测集。
