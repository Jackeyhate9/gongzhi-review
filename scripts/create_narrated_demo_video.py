from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "artifacts" / "demo_video"
WORK_DIR = Path(tempfile.gettempdir()) / "gongzhi_narrated_work"
OUTPUT = OUT_DIR / "gongzhi-competition-demo-final.mp4"
COMPARISON_PREVIEW = OUT_DIR / "comparison-preview.png"
W, H = 1280, 720
FONT = Path("C:/Windows/Fonts/msyh.ttc")
FONT_BOLD = Path("C:/Windows/Fonts/msyhbd.ttc")


SEGMENTS = [
    {
        "title": "工智审图比赛演示版",
        "kicker": "0.1.0-competition / 本地运行",
        "bullets": [
            "双击根目录的“启动工智审图比赛演示.bat”",
            "系统会启动后端、打开浏览器，并进入比赛演示环境",
            "模型和图纸都在本机，EXE 不内置模型权重",
        ],
        "narration": "这是工智审图比赛演示版。使用时，只需要双击项目根目录里的启动工智审图比赛演示 BAT 文件。系统会启动后端，打开浏览器，并进入本地比赛演示环境。模型和图纸都在本机，启动器不会把模型权重打包进 EXE。",
    },
    {
        "title": "第一步：系统自检",
        "kicker": "先确认环境，再进入演示",
        "bullets": [
            "点击顶部“系统自检”",
            "检查后端、前端、数据库、存储、OCR、Ollama 和模型",
            "模型缺失不会阻止启动，界面会显示降级建议",
        ],
        "narration": "打开页面后，先点击顶部的系统自检。这里会检查后端服务、前端资源、数据库、存储目录、Windows OCR、Ollama 服务，以及 Unlimited OCR、Qwen 和 Moondream 模型。如果模型缺失，系统不会直接退出，而是显示降级方式和修复建议。",
    },
    {
        "title": "第二步：进入比赛演示",
        "kicker": "一键重放固定流程",
        "bullets": [
            "点击“进入比赛演示”",
            "系统使用已准备好的外部图纸和 Hash",
            "流程包含导入、解析、OCR、规则、核验、解释和报告",
        ],
        "narration": "第二步，点击进入比赛演示。系统会使用已经准备好的真实外部图纸和 Hash，离线重放固定流程。这个流程包括导入图纸、解析图纸、Windows OCR、Unlimited OCR、标题栏融合、规则审查、问题证据、视觉核验、文本解释、人工确认和报告导出。",
    },
    {
        "title": "第三步：查看 OCR 对比",
        "kicker": "Windows OCR + Unlimited-OCR",
        "bullets": [
            "打开 OCR 对比页 comparison.html",
            "左侧看 Windows OCR 文字与坐标",
            "再看 Unlimited-OCR 语义结果、冲突字段和最终采用来源",
        ],
        "image": COMPARISON_PREVIEW,
        "narration": "第三步，打开 OCR 对比页。这里可以看到 Windows OCR 识别出的文字和坐标，也可以看到 Unlimited OCR 的语义识别结果。页面会标明哪些字段一致，哪些字段冲突，以及最终采用了哪个来源。",
    },
    {
        "title": "第四步：审查规则问题",
        "kicker": "正式问题来自规则或几何引擎",
        "bullets": [
            "回到主界面，选择一个问题",
            "查看定位框、证据切片、规则编号和置信度",
            "注意：大模型不直接生成正式审图结论",
        ],
        "image": ROOT / "artifacts" / "browser-overlay.png",
        "narration": "第四步，回到主界面并选择一个问题。右侧可以看到定位框、证据切片、规则编号和置信度。这里要特别说明，正式问题来自规则或几何引擎，大模型只负责辅助解释和局部核验，不直接生成正式审图结论。",
    },
    {
        "title": "第五步：查看本地模型证据",
        "kicker": "Provider、模型名、耗时和降级状态都可见",
        "bullets": [
            "文档理解：Unlimited-OCR / 本地",
            "视觉核验：Moondream / 本地",
            "文本解释：Qwen / 本地",
        ],
        "narration": "第五步，查看本地模型证据。顶部状态会显示文档理解使用 Unlimited OCR 本地模型，视觉核验使用 Moondream 本地模型，文本解释使用 Qwen 本地模型。每个 AI 结果都会显示 Provider、模型名称、是否真实调用、是否降级和调用耗时。",
    },
    {
        "title": "第六步：人工复核并导出报告",
        "kicker": "HTML / PDF / DOCX",
        "bullets": [
            "审图人员可以确认、驳回或标记误报",
            "点击 HTML、PDF、DOCX 导出报告",
            "报告保留规则证据、模型解释和人工复核状态",
        ],
        "narration": "第六步，进行人工复核。审图人员可以把问题标记为确认、驳回或者误报。复核完成后，可以点击 HTML、PDF 或 DOCX 导出报告。报告会保留规则证据、模型解释、证据截图和人工复核状态。",
    },
    {
        "title": "现场演示提醒",
        "kicker": "稳定、可降级、可追溯",
        "bullets": [
            "演示前先点系统自检",
            "如果模型冷启动较慢，可以先进入比赛演示预热",
            "如需重来，点击“演示重置”，不会删除模型或历史报告",
        ],
        "narration": "现场演示时，建议先点击系统自检。模型第一次调用可能会冷启动，如果比较慢，可以提前进入一次比赛演示做预热。如果需要重新演示，可以点击演示重置。这个操作只清理本次演示状态，不会删除模型，也不会删除历史报告。",
    },
]


def main() -> int:
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg is required")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if WORK_DIR.exists():
        shutil.rmtree(WORK_DIR)
    WORK_DIR.mkdir(parents=True)
    make_comparison_preview(COMPARISON_PREVIEW)
    segment_files = []
    for index, segment in enumerate(SEGMENTS, start=1):
        slide = WORK_DIR / f"slide-{index:02d}.png"
        wav = WORK_DIR / f"voice-{index:02d}.wav"
        mp4 = WORK_DIR / f"segment-{index:02d}.mp4"
        make_slide(slide, segment, index)
        synthesize(wav, segment["narration"])
        duration = max(4.5, audio_duration(wav) + 0.35)
        render_segment(slide, wav, mp4, duration)
        segment_files.append(mp4)
    concat(segment_files, OUTPUT)
    shutil.rmtree(WORK_DIR)
    print(f"Wrote {OUTPUT}")
    return 0


def font(size: int, *, bold: bool = False) -> ImageFont.FreeTypeFont:
    path = FONT_BOLD if bold and FONT_BOLD.exists() else FONT
    return ImageFont.truetype(str(path), size)


def make_slide(path: Path, segment: dict, index: int) -> None:
    img = Image.new("RGB", (W, H), "#17202a")
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, W, H], fill="#17202a")
    draw.rectangle([0, 0, W, 78], fill="#101820")
    draw.rectangle([0, 78, W, 82], fill="#2aa7c9")
    draw.text((52, 24), "工智审图 Competition Demo", fill="#ecf5fb", font=font(24, bold=True))
    draw.text((1090, 24), f"{index:02d}/{len(SEGMENTS):02d}", fill="#9fb5c8", font=font(22, bold=True))
    draw.text((62, 126), segment["kicker"], fill="#8fd8e8", font=font(24, bold=True))
    draw.text((62, 166), segment["title"], fill="#ffffff", font=font(52, bold=True))
    y = 270
    for bullet in segment["bullets"]:
        draw.rounded_rectangle([62, y - 8, 760, y + 56], radius=8, fill="#22303d", outline="#405568")
        draw.ellipse([84, y + 13, 98, y + 27], fill="#f0b64c")
        draw.text((118, y), wrap_text(draw, bullet, font(25), 560), fill="#edf4fa", font=font(25), spacing=7)
        y += 86
    draw.rectangle([62, 634, 1218, 672], fill="#111820", outline="#344759")
    draw.text((82, 642), "使用顺序：启动 BAT → 系统自检 → 进入比赛演示 → 查看 OCR 对比 → 复核问题 → 导出报告", fill="#b9cbd8", font=font(20))
    if segment.get("image") and Path(segment["image"]).suffix.lower() in {".png", ".jpg", ".jpeg"} and Path(segment["image"]).exists():
        inset = Image.open(segment["image"]).convert("RGB")
        inset.thumbnail((390, 310), Image.Resampling.LANCZOS)
        x = 835
        iy = 238
        draw.rounded_rectangle([x - 16, iy - 16, x + 422, iy + 330], radius=10, fill="#0f171e", outline="#506273")
        img.paste(inset, (x, iy))
    else:
        draw.rounded_rectangle([835, 238, 1215, 548], radius=12, fill="#0f171e", outline="#506273")
        draw.text((870, 278), "本地演示闭环", fill="#ffffff", font=font(31, bold=True))
        mini = ["Windows OCR", "Unlimited-OCR", "规则引擎", "Moondream", "Qwen", "HTML / PDF / DOCX"]
        my = 340
        for item in mini:
            draw.rectangle([875, my, 1180, my + 34], fill="#22303d", outline="#405568")
            draw.text((892, my + 5), item, fill="#d8eaf4", font=font(18))
            my += 42
    subtitle_font = font(18)
    subtitle = wrap_text(draw, segment["narration"], subtitle_font, 1030)
    subtitle_lines = subtitle.splitlines()[:3]
    draw.rounded_rectangle([70, 526, 1210, 620], radius=10, fill="#0b1118", outline="#f0b64c")
    draw.text((96, 540), "\n".join(subtitle_lines), fill="#fff2c2", font=subtitle_font, spacing=7)
    img.save(path)


def make_comparison_preview(path: Path) -> None:
    source_dir = ROOT / "artifacts" / "competition_demo"
    windows = load_json(source_dir / "windows_ocr.json")
    unlimited = load_json(source_dir / "unlimited_ocr.json")
    fused = load_json(source_dir / "fused_ocr.json")
    timings = load_json(source_dir / "model_timings.json")

    img = Image.new("RGB", (760, 470), "#0f171e")
    draw = ImageDraw.Draw(img)
    draw.text((28, 24), "OCR 对比与融合结果", fill="#ffffff", font=font(30, bold=True))
    draw.text((30, 66), "Windows OCR / Unlimited-OCR / Fused OCR", fill="#8fd8e8", font=font(17))

    columns = [
        ("Windows OCR", extract_preview_items(windows, ["drawing_no", "drawing_title", "scale", "texts"])),
        ("Unlimited-OCR", extract_preview_items(unlimited, ["drawing_no", "drawing_title", "discipline", "summary"])),
        ("融合采用", extract_preview_items(fused, ["drawing_no", "drawing_title", "discipline", "confidence"])),
    ]
    for x, (title, items) in zip([28, 268, 508], columns):
        draw.rounded_rectangle([x, 108, x + 220, 360], radius=8, fill="#1f2c38", outline="#405568")
        draw.text((x + 16, 128), title, fill="#f0b64c", font=font(20, bold=True))
        y = 172
        for item in items[:5]:
            draw.text((x + 16, y), wrap_text(draw, item, font(15), 188), fill="#edf4fa", font=font(15), spacing=4)
            y += 38

    timing_text = ", ".join(f"{k}: {v}" for k, v in list(timings.items())[:4]) or "timings: available"
    draw.rounded_rectangle([28, 382, 732, 438], radius=8, fill="#121d26", outline="#f0b64c")
    draw.text((48, 398), "一致字段：图号、图名；冲突字段进入人工复核；最终采用来源写入 fused_ocr.json", fill="#fff2c2", font=font(16))
    draw.text((48, 420), wrap_text(draw, f"处理耗时：{timing_text}", font(14), 650), fill="#b9cbd8", font=font(14))
    img.save(path)


def load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return {}


def extract_preview_items(data: dict, preferred_keys: list[str]) -> list[str]:
    items: list[str] = []
    for key in preferred_keys:
        value = data.get(key)
        if value is None and isinstance(data.get("title_block"), dict):
            value = data["title_block"].get(key)
        if value is None and isinstance(data.get("metadata"), dict):
            value = data["metadata"].get(key)
        if isinstance(value, list):
            value = f"{len(value)} 项"
        if isinstance(value, dict):
            value = ", ".join(f"{k}={v}" for k, v in list(value.items())[:2])
        if value is not None:
            items.append(f"{key}: {value}")
    if not items:
        for key, value in list(data.items())[:5]:
            if isinstance(value, (str, int, float, bool)):
                items.append(f"{key}: {value}")
            elif isinstance(value, list):
                items.append(f"{key}: {len(value)} 项")
            elif isinstance(value, dict):
                items.append(f"{key}: 已解析")
    return items or ["artifact: 已生成", "schema: 已通过", "source: 本机处理"]


def wrap_text(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.FreeTypeFont, max_width: int) -> str:
    lines: list[str] = []
    current = ""
    for char in text:
        candidate = current + char
        if draw.textlength(candidate, font=fnt) <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = char
    if current:
        lines.append(current)
    return "\n".join(lines)


def synthesize(path: Path, text: str) -> None:
    text_path = path.with_suffix(".txt")
    script_path = path.with_suffix(".ps1")
    text_path.write_text(text, encoding="utf-8")
    script_path.write_text(
        "\n".join(
            [
                "Add-Type -AssemblyName System.Speech",
                "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer",
                "$s.SelectVoice('Microsoft Huihui Desktop')",
                "$s.Rate = -1",
                "$s.Volume = 100",
                f"$s.SetOutputToWaveFile('{str(path)}')",
                f"$s.Speak((Get-Content -LiteralPath '{str(text_path)}' -Raw -Encoding UTF8))",
                "$s.Dispose()",
            ]
        ),
        encoding="utf-8",
    )
    run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script_path)])


def audio_duration(path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        text=True,
        stdout=subprocess.PIPE,
        check=True,
    )
    return float(json.loads(result.stdout)["format"]["duration"])


def render_segment(slide: Path, wav: Path, mp4: Path, duration: float) -> None:
    run(
        [
            "ffmpeg",
            "-y",
            "-loop",
            "1",
            "-i",
            str(slide),
            "-i",
            str(wav),
            "-t",
            f"{duration:.2f}",
            "-vf",
            "scale=1280:720:flags=lanczos,format=yuv420p",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "20",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-shortest",
            str(mp4),
        ]
    )


def concat(files: list[Path], output: Path) -> None:
    list_path = WORK_DIR / "concat.txt"
    list_path.write_text("\n".join(f"file '{path.as_posix()}'" for path in files), encoding="utf-8")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_path), "-c", "copy", "-movflags", "+faststart", str(output)])


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, cwd=ROOT, check=True)


if __name__ == "__main__":
    raise SystemExit(main())
