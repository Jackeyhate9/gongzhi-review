# 当前状态审计：工智审图 MVP

审计时间：2026-07-03  
审计范围：当前工作树 `E:\Documents\工程` 的后端、前端、规则、数据、测试、报告与运行脚本。

## 结论摘要

当前项目已经具备可运行的“Demo + 上传解析 + 规则检查 + 证据报告 + Mock/远程文本 Provider 降级”闭环，但距离“可接入真实 LLM/VLM 的最小可参赛 AI 审图 MVP”仍有差距。

主要事实：

- Demo 12 项问题不是直接读取 `expected_issues.json` 作为结果，而是由 `rules/demo/rules.json` 的 20 条演示规则通过 `run_rules()` 动态产生。
- Demo 图纸对象来自 SVG 内嵌的 `gongzhi-demo-objects` JSON 元数据，仍属于合成数据路径。
- 上传路径已经支持 PDF、PNG/JPG、SVG、DXF、IFC、DWG 的识别与降级处理，其中 PDF/DXF/图片有实际 adapter，但 OCR 目前依赖 sidecar 文件，不是内置 OCR 模型。
- 已有 `MockProvider`、OpenAI-Compatible Provider、Ollama Provider 和 Pydantic 校验雏形，但集中在 `src/gongzhi_review/llm.py`，尚未形成目标要求的 `backend/ai/providers`、schemas、prompts、service、capability router、retry、json repair 分层。
- 当前没有 VLM/多模态局部核验，没有低置信度区域切片传入视觉模型，没有 Provider 调用日志。
- 当前正式问题均由规则/几何检查产生并带 evidence，LLM 不直接生成正式问题；这是正确边界，需要保持。

## P0 逐项审计

1. 当前 12 项问题来自动态规则还是固定 JSON？

   来自动态规则。`run_demo_pipeline()` 构建 Demo、加载项目、加载规则，然后调用 `run_rules(state, rules)` 生成 issues。`rules.py` 中 20 条 rule 的 `check_type` 映射到确定性检查函数，最终产出 12 项 Demo issues。

2. `expected_issues.json` 是否被直接作为运行结果？

   不是。`data/demo_project/expected_issues.json` 由 `build_demo_project()` 生成，作为 smoke/回归验收期望使用。主运行链路没有读取它作为 `state.issues`。

3. 图纸对象是解析生成还是预加载？

   Demo 图纸对象来自 SVG 内嵌 JSON 元数据，由 `parse_demo_svg()` 解析生成 `EngineeringObject`。上传文件对象由 adapter 解析或降级占位生成。

4. 当前 SVG 是否携带隐藏对象数据？

   是。Demo SVG 内含 `<script id="gongzhi-demo-objects" type="application/json">...</script>`，解析器正是读取这段元数据。

5. PDF、PNG、DXF、IFC 当前分别走什么流程？

   - PDF：`PyMuPDF` 提取文本块；如果存在同名 `.ocr.json` 或 `.ocr.txt`，补入 sidecar OCR 文本块；失败时生成低置信度人工复核占位对象。
   - PNG/JPG：`Pillow` 读取尺寸/模式并生成图像页对象；可叠加 sidecar OCR；尚无内置 OCR。
   - DXF：`ezdxf` 读取 modelspace，解析 LINE、LWPOLYLINE/POLYLINE、CIRCLE、INSERT、TEXT、MTEXT 等常见实体，并按图层/实体名粗分类。
   - IFC：当前仅识别文件并生成 `ifc_adapter` 占位对象，再由 IFC 演示规则产生人工复核问题；尚未接入 IfcOpenShell。
   - DWG：识别文件并生成转换提示，不阻塞 MVP，建议转为 DXF/PDF。

6. MockProvider 的实现位置？

   当前在 `src/gongzhi_review/llm.py`，类名 `MockProvider`。

7. 是否已有 OpenAI-Compatible Provider？

   有。`OpenAICompatibleProvider` 使用 `OPENAI_BASE_URL`、`OPENAI_API_KEY`、`OPENAI_MODEL` 调用 `/chat/completions`，要求 JSON object 响应，并在失败时降级到 Mock。

8. 是否已有 Ollama Provider？

   有。`OllamaProvider` 使用 `OLLAMA_BASE_URL`、`OLLAMA_MODEL` 调用 `/api/generate`，`format=json`，失败时降级到 Mock。

9. LLM 当前是否实际参与任何流程？

   有限参与。报告生成中的 `render_report()` 和 `_report_lines()` 会调用 `get_provider().report_summary()` 生成报告摘要。`classify_discipline()` 和 `explain_issue()` 已有 Provider 方法，但当前上传专业分类仍主要走文件名/人工 override，问题解释没有进入 issue 生成或报告详情。

10. 是否存在 Provider 调用日志？

   不存在持久化调用日志。当前只有 Provider 返回对象里的 `metadata` 字段记录 provider、fallback 和 raw_error，无法审计每次 prompt、schema、延迟、错误和降级原因。

11. 是否存在 Pydantic Schema 校验？

   存在。核心领域模型在 `models.py`；Provider 输出模型在 `llm.py`，包括 `DisciplineClassification`、`IssueNarrative`、`ReportNarrative` 等，并通过 `model_validate()` 校验。

12. 报告中的说明与建议是模板还是模型生成？

   免责声明和报告结构是模板；报告摘要通过 Provider 生成或 Mock 降级生成。单个问题说明仍来自规则函数中的确定性文本，不是模型生成。

13. 当前前后端启动命令？

   - 安装 Python 依赖：`python -m pip install -e ".[dev]"`
   - 安装前端依赖：`npm ci`
   - 生成 Demo：`python scripts/run_demo.py`
   - smoke：`python scripts/smoke_test.py`
   - 后端与前端生产入口：`npm run build` 后运行 `python scripts/start_web.py`
   - Web 地址：`http://127.0.0.1:8000/`

14. 当前测试是否通过？

   已通过：

   ```text
   python -m pytest
   22 passed

   python scripts/smoke_test.py
   drawings=3, objects=31, rules=20, issues=12, precision=1.0, recall=1.0
   upload/pdf/image/ifc/dxf/browser-facing API smoke 均返回成功
   ```

   前端上一轮已通过：

   ```text
   npm run test
   npm run build
   npm run verify:browser
   ```

15. 当前 LICENSE 和第三方声明是否完整？

   有 `LICENSE`，内容为 MIT License；有 `THIRD_PARTY_NOTICES.md`，但目前只声明未复制第三方源码/数据集，并提示生产再审 runtime dependency licenses。对参赛 MVP 可接受，对生产发布仍不完整。

## 关键缺口

- Provider 层需要拆分成明确模块：providers、schemas、prompts、service、capability router、retry、json repair、call logs。
- 需要区分文本模型与视觉模型配置，支持 OpenAI-Compatible/Ollama 的 text 和 vision 独立配置。
- 需要 Provider 设置与连接测试 API，以及前端可见的配置/测试状态。
- 需要低置信度对象或规则 issue 的区域切片，并把切片交给 VLM 做局部核验。
- 需要模型输出 Schema 与 prompt 文件化，不应继续把 prompt、schema、HTTP 调用混在一个 `llm.py`。
- 需要让模型解释进入问题详情/报告，但仍保持“大模型不得生成正式问题”的边界。
- 需要真实链路样例与测试：真实 PDF、图片、DXF 上传后，经过 adapter、规则、证据、报告，并记录 Provider 降级或调用结果。

## 下一步

进入 P1：建立可切换 LLM/VLM Provider 层，并在不破坏现有 Mock 可运行路径的前提下，逐步替换 `src/gongzhi_review/llm.py` 的集中式实现。
