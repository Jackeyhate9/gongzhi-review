# 最小可参赛 MVP 验证说明

本文记录当前工作树已经可验证的 AI 审图闭环能力。

## 可验证链路

当前 smoke 与 e2e 覆盖以下链路：

1. 内置三专业 Demo
   - 3 张图纸；
   - 31 个统一工程对象；
   - 20 条演示规则；
   - 12 项规则/几何问题；
   - HTML、PDF、DOCX 报告；
   - 证据整图标注；
   - 局部区域切片；
   - Mock VLM 局部核验；
   - Mock LLM 问题解释。

2. 真实 PDF 上传
   - `PyMuPDF` 提取文本块；
   - 聚合文本后调用 AI 专业分类；
   - 调用 AI 标题栏抽取；
   - 写回 `Drawing.discipline`、`Drawing.sheet_number`、`Drawing.ai_classification`、`Drawing.title_block`；
   - 进入规则检查、证据生成和报告导出。

2.1 一键真实格式样例

   前端顶栏“真实样例”按钮会调用 `POST /api/samples/real/load`，自动生成并审查：

   - `electrical_real_sample.pdf`：走 `PyMuPDF` 文本提取；
   - `architecture_real_sample.png` + `.ocr.json`：走 `Pillow` 图像读取和 sidecar OCR；
   - `structure_real_sample.dxf`：走 `ezdxf` 矢量实体提取。

   该样例不读取 Demo SVG 隐藏对象数据，使用与上传一致的真实文件 adapter 链路。

3. PNG/JPG 上传
   - `Pillow` 读取图像尺寸；
   - 可用同名 `.ocr.json` 或 `.ocr.txt` sidecar 补充 OCR 文本；
   - 低置信度对象进入人工复核规则；
   - 证据切片与视觉核验结果写入 evidence。

4. DXF 上传
   - `ezdxf` 读取 modelspace；
   - 支持 LINE、LWPOLYLINE/POLYLINE、CIRCLE、INSERT、TEXT、MTEXT；
   - 映射为统一工程对象；
   - 进入规则检查和报告链路。

5. IFC/DWG 降级
   - IFC 当前生成基础质量复核问题，预留 IfcOpenShell adapter；
   - DWG 当前识别文件并提示转换为 DXF/PDF，不阻塞 MVP。

## 自动验证命令

```powershell
python -m pytest
python scripts/smoke_test.py
npm run test
npm run build
npm run verify:browser
```

当前 `python scripts/smoke_test.py` 应包含以下关键字段：

```json
{
  "precision": 1.0,
  "recall": 1.0,
  "api": {
    "metadata_upload_status": 200,
    "metadata_discipline": "electrical",
    "metadata_sheet_number": "E-PLAN-001",
    "metadata_has_ai": true,
    "dxf_upload_status": 200,
    "dxf_extracted_objects": 2
  }
}
```

## 关键产物

- Provider 调用日志：`artifacts/provider_calls.jsonl`
- Provider 本地设置：`artifacts/provider_settings.json`
- 整图标注证据：`artifacts/evidence/<project_id>/`
- 局部核验切片：`artifacts/evidence_slices/<project_id>/`
- Smoke 报告：`artifacts/smoke_report.json`
- 浏览器截图：`artifacts/browser-overlay.png`

## Provider 设置与日志

前端工作台提供“模型设置”面板，可配置：

- 文本模型 Provider：Mock / OpenAI-Compatible / Ollama；
- 视觉模型 Provider：Mock / OpenAI-Compatible / Ollama；
- OpenAI-Compatible Base URL、文本模型、视觉模型、API Key；
- Ollama Base URL、文本模型、视觉模型；
- 连接测试；
- 最近 Provider 调用日志。

后端 API：

- `GET /api/provider`：当前生效 Provider 状态；
- `GET /api/provider/settings`：读取本地设置，不返回明文 API Key；
- `POST /api/provider/settings`：保存本地设置；
- `POST /api/provider/test`：测试文本/视觉 Provider；
- `GET /api/provider/logs`：读取最近调用日志。
- `POST /api/samples/real/load`：生成并审查真实 PDF/PNG/DXF 样例项目。

显式环境变量优先级高于本地设置文件，便于命令行、CI 或部署时强制指定 Provider。

## 安全边界

- 没有 API Key 时使用 Mock Provider，完整链路仍可运行。
- OpenAI-Compatible 与 Ollama Provider 可通过环境变量切换。
- 文本模型与视觉模型已在 capability router 中分离。
- 模型失败时规则引擎不中断，Provider 结果降级并记录日志。
- 所有正式问题仍由规则/几何引擎生成，并必须携带 evidence。
- LLM/VLM 只能生成解释、标题栏抽取、局部核验和人工复核建议，不能凭空生成正式问题。
