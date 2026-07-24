# Windows 桌面启动包

版本：`0.1.0-competition`

## 交付方式

当前比赛版采用最小风险方案：

- `scripts/run_desktop.py`：Python 桌面启动器，带启动日志窗口。
- `scripts/build_windows_launcher.py`：使用 PyInstaller 生成 `GongzhiReviewLauncher.exe`。
- 默认打开系统浏览器访问 `http://127.0.0.1:8010`。

## 构建命令

```powershell
python scripts/build_windows_launcher.py
```

如果提示 PyInstaller 未安装：

```powershell
python -m pip install pyinstaller
python scripts/build_windows_launcher.py
```

生成位置：

```text
dist/launcher/GongzhiReviewLauncher.exe
```

## 启动器行为

1. 检查端口 `8010`。
2. 如果后端已健康运行，直接打开浏览器。
3. 如果端口空闲，启动 `uvicorn gongzhi_review.web:app`。
4. 等待 `/api/system/self-check` 通过响应。
5. 打开默认浏览器。
6. 在窗口中显示启动日志和系统自检结果。
7. 使用 `%LOCALAPPDATA%\GongzhiReview\launcher.lock` 防止重复启动。
8. 日志写入 `%LOCALAPPDATA%\GongzhiReview\logs\launcher-YYYYMMDD.log`。
9. 退出时提示是否关闭由启动器拉起的后端。

## 模型边界

EXE 不内置以下内容：

- Unlimited-OCR GGUF；
- Qwen 35B 模型；
- Moondream 模型；
- Ollama 模型缓存；
- 外部测试图纸 PDF。

启动器只检查模型是否存在。模型缺失时系统仍启动，并在“系统自检”页面显示模型名称、安装建议和可用降级方式。

## 运行模式

启动器默认设置：

```text
GONGZHI_MODE=competition-demo
TEXT_PROVIDER=ollama
VISION_PROVIDER=ollama
TEXT_MODEL=qwen3.6-35b-ts:latest
VISION_MODEL=moondream
UNLIMITED_OCR_OLLAMA_MODEL=unlimitedocrlocal:latest
```

降级顺序：

1. Unlimited-OCR 失败，降级到 Windows OCR。
2. Moondream 失败，仅展示规则证据。
3. Qwen 失败，使用模板解释。
4. Ollama 完全失败，使用 Mock。
5. 规则引擎始终运行。
