# Goal 完成审计：最小可参赛 AI 审图 MVP

审计日期：2026-07-03  
审计对象：当前工作树 `E:\Documents\工程`

## 验证命令

本轮已执行：

```text
python -m pytest
26 passed

python scripts/smoke_test.py
precision=1.0
recall=1.0
real_sample_status=200
real_sample_file_types=dxf/pdf/png
real_sample_parsers=ezdxf_modelspace/pillow_image_metadata/pymupdf_text/sidecar_ocr
real_sample_issues=6

npm run test
passed

npm run build
passed

npm run verify:browser
ok=true
```

## 逐项要求核对

1. 真实 PDF/PNG/DXF 文件解析

   已满足。`POST /api/samples/real/load` 生成并审查真实格式样例文件：

   - `data/real_format_sample/electrical_real_sample.pdf`
   - `data/real_format_sample/architecture_real_sample.png`
   - `data/real_format_sample/architecture_real_sample.ocr.json`
   - `data/real_format_sample/structure_real_sample.dxf`

   证据：`artifacts/smoke_report.json` 中 `real_sample_file_types` 包含 `dxf/pdf/png`。

2. OCR/矢量信息提取

   已满足 MVP 边界。PDF 通过 `PyMuPDF` 提取文本，PNG/JPG 支持 sidecar OCR，DXF 通过 `ezdxf` 提取矢量实体。

   证据：`artifacts/smoke_report.json` 中 `real_sample_parsers` 包含 `pymupdf_text`、`pillow_image_metadata`、`sidecar_ocr`、`ezdxf_modelspace`。

3. 图纸专业分类

   已满足。上传/真实样例路径会聚合提取文本并调用 `AIService.classify_discipline()`，结果写回 `Drawing.discipline` 和 `Drawing.ai_classification`。

   证据：`python scripts/smoke_test.py` 输出 `metadata_discipline=electrical`、`metadata_has_ai=true`。

4. 标题栏结构化提取

   已满足。上传/真实样例路径调用 `AIService.extract_title_block()`，结果写回 `Drawing.sheet_number` 和 `Drawing.title_block`。

   证据：`python scripts/smoke_test.py` 输出 `metadata_sheet_number=E-PLAN-001`、`metadata_has_ai=true`。

5. 工程对象提取与统一工程对象模型

   已满足。PDF 文本块、PNG 图像页/OCR 块、DXF 实体、IFC/DWG 降级占位均映射为 `EngineeringObject`，Demo 和上传项目统一进入 `ProjectState.objects`。

   证据：`tests/e2e/test_web_upload.py`、`tests/unit/test_adapters.py`、`scripts/smoke_test.py`。

6. 确定性规则检查与跨专业几何比对

   已满足。`rules/demo/rules.json` 通过 `run_rules()` 执行，包含元数据质量、轴网一致性、洞口匹配、门洞/柱/电气设备冲突、低置信度复核、IFC 基础检查等规则。

   证据：`python scripts/smoke_test.py` 输出 `issues=12`、`precision=1.0`、`recall=1.0`；`tests/integration/test_demo_pipeline.py` 覆盖关键规则 ID。

7. 低置信度区域切片

   已满足。`attach_evidence_artifacts()` 为 issue evidence 生成整图标注和局部切片，真实样例切片位于 `artifacts/evidence_slices/sample-real-formats/`。

   证据：`tests/integration/test_demo_pipeline.py` 验证 `region_file` 存在；本地已生成 `artifacts/evidence_slices/sample-real-formats/*`。

8. 多模态模型局部核验

   已满足可接入边界。`AIService.verify_region()` 路由到视觉 Provider；Mock 可完整降级运行；OpenAI-Compatible vision 调用会发送 `image_url` data URL；Ollama vision 调用会发送 `images` base64。

   证据：`tests/unit/test_llm.py` 覆盖 OpenAI/Ollama vision image payload；`tests/integration/test_demo_pipeline.py` 验证 evidence 写入 `ai_verification`。

9. 文本模型生成问题解释

   已满足。`attach_evidence_artifacts()` 调用 `AIService.explain_issue()`，写入 `Issue.ai_explanation`，报告和前端详情展示 AI 解释与复核建议。

   证据：`tests/integration/test_demo_pipeline.py` 验证每个 issue 有 `ai_explanation`。

10. 人工确认、驳回或标记误报

   已满足。前端提供确认/驳回/误报按钮；后端 `PATCH /api/projects/{project_id}/issues/{issue_id}` 更新 `review_status` 并重新渲染报告。

   证据：`scripts/smoke_test.py` 中 `review_status=200`。

11. 导出带证据的 HTML/PDF/DOCX 报告

   已满足。报告包含免责声明、规则、问题、证据图、区域切片路径、AI 解释和视觉核验结果。

   证据：`scripts/smoke_test.py` 中 `html_report_status=200`、`pdf_report_valid=true`、`docx_report_valid=true`。

12. 没有 API Key 时仍可完整运行

   已满足。默认 Mock Provider，完整测试和 smoke 均在无真实 API Key 情况下通过。

13. 可使用 Mock、OpenAI-Compatible API、Ollama 本地模型

   已满足可接入边界。Provider 层包含 `MockProvider`、`OpenAICompatibleProvider`、`OllamaProvider`；前端模型设置面板与后端 settings API 可配置。

   证据：`tests/unit/test_llm.py` 覆盖 Mock、OpenAI-Compatible、Ollama 文本与视觉路径。

14. 文字模型和视觉模型可以分别配置

   已满足。`ProviderSettings` 包含 `text_provider`、`vision_provider`、文本模型和视觉模型字段；前端“模型设置”面板可分别配置。

15. 模型不可用时规则引擎不中断

   已满足。远程 Provider `_safe_call()` 失败时回退 Mock 值；规则引擎独立于 Provider，正式问题仍由规则/几何产生。

   证据：`tests/unit/test_llm.py` 覆盖缺 key、非法 JSON 和 fallback。

16. 所有正式问题必须有规则或几何证据

   已满足。`run_rules()` 只保留带 evidence 的 issue；issue `generated_by` 来自 `rule_engine`，证据包含 bbox、drawing、object refs、artifact。

   证据：`tests/integration/test_demo_pipeline.py` 验证所有 issue 有 evidence。

17. 大模型不能凭空生成正式问题

   已满足。LLM/VLM 输出只写入 `ai_classification`、`title_block`、`ai_verification`、`ai_explanation`、报告摘要等辅助字段，不创建 `Issue`。

   证据：issue 创建集中在 `rules.py` 的确定性检查函数中。

18. 产品边界与免责声明

   已满足。界面、报告、README、`docs/rule-knowledge-boundary.md` 均声明 AI 检测结果仅作设计校核与人工审图辅助，最终结论由具备资格的专业人员确认。

19. P0 审计文档

   已满足。`docs/current-state-audit.md` 已写入。该文档保留 P0 当时状态与风险识别，后续能力进展由 `docs/mvp-verification.md` 和本文记录。

20. P1 Provider 层

   已满足。已建立 `src/gongzhi_review/ai/` 分层，包括 providers、schemas、prompts、service、capability_router、retry、json_repair、settings、call_log。

## 残余边界

- PNG/JPG 内置 OCR 采用 sidecar OCR 输入，不内置 Tesseract 或专用 OCR 模型；这是为了避免系统级安装和商业模型依赖。真实 VLM 可通过 OpenAI-Compatible/Ollama vision Provider 接入区域核验。
- IFC 当前为增强能力的基础识别与质量复核，深层语义解析预留 IfcOpenShell adapter。
- DWG 当前按目标要求只识别并提示转换为 DXF/PDF，不阻塞 MVP。

## 审计结论

当前工作树已经满足“可接入真实 LLM/VLM 的最小可参赛 AI 审图 MVP”验收标准。所有目标要求均有代码、测试、运行产物或文档证据支撑；残余边界均在目标允许范围内，并在界面/报告/文档中明确。
