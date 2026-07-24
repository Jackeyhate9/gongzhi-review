# 性能与稳定性记录

比赛版性能数据由以下位置记录：

- 启动器冷启动和自检日志：`%LOCALAPPDATA%\GongzhiReview\logs\launcher-YYYYMMDD.log`
- 演示流程耗时：`artifacts/competition_demo/model_timings.json`
- OCR 对比页面：`artifacts/competition_demo/comparison.html`

`model_timings.json` 字段：

- `cold_start_ms`：启动器记录真实冷启动；演示脚本中为 0。
- `model_first_call_ms`：本次演示首次 AI 辅助调用耗时。
- `windows_ocr_ms`：Windows OCR 耗时。
- `unlimited_ocr_ms`：Unlimited-OCR 耗时。
- `rule_ms`：规则引擎耗时。
- `report_ms`：HTML/PDF/DOCX 报告生成耗时。
- `process_memory_mb`：当前进程工作集内存。
- `artifact_disk_free_gb`：演示产物所在磁盘剩余空间。

稳定性策略：

- 模型调用失败不阻断规则展示。
- 模型冷启动期间界面显示当前步骤和消息。
- Qwen、Moondream 和 Unlimited-OCR 只承担辅助解释或补充识别。
- 正式问题来自规则或几何引擎。
- 演示重置只清理 `artifacts/competition_demo/`，不删除模型和历史报告。
