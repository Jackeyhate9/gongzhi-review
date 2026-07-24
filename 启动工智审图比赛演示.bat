@echo off
chcp 65001 >nul
setlocal

cd /d "%~dp0"
set "GONGZHI_ROOT=%~dp0"
set "GONGZHI_MODE=competition-demo"
set "GONGZHI_PORT=8010"
set "TEXT_PROVIDER=ollama"
set "VISION_PROVIDER=ollama"
set "TEXT_MODEL=qwen3.6-35b-ts:latest"
set "VISION_MODEL=moondream"
set "UNLIMITED_OCR_OLLAMA_MODEL=unlimitedocrlocal:latest"
set "COMPETITION_DEMO_MAX_ISSUES=12"

echo.
echo [工智审图] 比赛演示启动中...
echo 项目目录: %CD%
echo 端口: %GONGZHI_PORT%
echo.

if exist "%CD%\dist\launcher\GongzhiReviewLauncher.exe" (
  start "" "%CD%\dist\launcher\GongzhiReviewLauncher.exe"
  exit /b 0
)

echo 未找到 dist\launcher\GongzhiReviewLauncher.exe，改用 Python 启动器。
python "%CD%\scripts\run_desktop.py"
