from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from gongzhi_review.ocr import OCRService


def main() -> int:
    parser = argparse.ArgumentParser(description="Test configured OCR providers on one image or PDF.")
    parser.add_argument("--image", "--file", dest="image", default="", help="Path to a PNG/JPG/PDF test file.")
    parser.add_argument("--providers", default="sidecar,windows-ocr,paddle,unlimited-ocr,vision", help="Comma separated providers.")
    args = parser.parse_args()

    output_dir = Path("artifacts")
    output_dir.mkdir(parents=True, exist_ok=True)
    path = Path(args.image) if args.image else Path("data/real_format_sample/architecture_real_sample.png")
    report = {"input": str(path), "exists": path.exists(), "providers": []}
    if not path.exists():
        report["error"] = "input file does not exist"
    else:
        for provider in [item.strip() for item in args.providers.split(",") if item.strip()]:
            service = OCRService(provider)
            blocks, results = service.extract(path, [0, 0, 100, 100])
            report["providers"].append(
                {
                    "provider": provider,
                    "block_count": len(blocks),
                    "has_bbox": any(block.bbox for block in blocks),
                    "avg_confidence": _avg([block.confidence for block in blocks if block.confidence is not None]),
                    "results": [result.model_dump() for result in results],
                }
            )
    json_path = output_dir / "ocr_comparison.json"
    html_path = output_dir / "ocr_comparison.html"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    html_path.write_text(_html(report), encoding="utf-8")
    print(f"Wrote {json_path} and {html_path}")
    return 0 if report.get("exists") else 2


def _avg(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 4) if values else None


def _html(report: dict) -> str:
    rows = []
    for item in report.get("providers", []):
        result = item.get("results", [{}])[0] if item.get("results") else {}
        rows.append(
            "<tr>"
            f"<td>{item.get('provider')}</td>"
            f"<td>{item.get('block_count')}</td>"
            f"<td>{item.get('has_bbox')}</td>"
            f"<td>{item.get('avg_confidence')}</td>"
            f"<td>{result.get('available')}</td>"
            f"<td>{result.get('error') or '; '.join(result.get('warnings') or [])}</td>"
            "</tr>"
        )
    return (
        "<!doctype html><html lang=\"zh-CN\"><meta charset=\"utf-8\"><title>OCR 对比</title>"
        "<body><h1>OCR Provider 对比</h1>"
        f"<p>输入文件：{report.get('input')}；存在：{report.get('exists')}</p>"
        "<table border=\"1\" cellspacing=\"0\" cellpadding=\"6\"><thead><tr>"
        "<th>Provider</th><th>文本块</th><th>bbox</th><th>平均置信度</th><th>可用</th><th>错误/警告</th>"
        "</tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></body></html>"
    )


if __name__ == "__main__":
    raise SystemExit(main())
