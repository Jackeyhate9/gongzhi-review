from __future__ import annotations

import hashlib
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path


SOURCE_PAGE = "https://coremng.dcp.ufl.edu/rinkerhall/drawings.htm"
MAX_BYTES = 25 * 1024 * 1024


def main() -> int:
    target_dir = Path("data/external_test")
    target_dir.mkdir(parents=True, exist_ok=True)
    html = _read_url(SOURCE_PAGE, max_bytes=2 * 1024 * 1024).decode("utf-8", errors="ignore")
    links = _pdf_links(html)
    chosen = _choose_link(links)
    if not chosen:
        print("No PDF link found on source page.")
        return 1
    file_url = urllib.parse.urljoin(SOURCE_PAGE, chosen)
    payload, content_type = _download_pdf(file_url)
    if not payload.startswith(b"%PDF"):
        print("Downloaded content is not a PDF.")
        return 1
    name = Path(urllib.parse.urlparse(file_url).path).name or "external_drawing.pdf"
    path = target_dir / name
    path.write_bytes(payload)
    sha256 = hashlib.sha256(payload).hexdigest()
    record = {
        "source_page": SOURCE_PAGE,
        "file_url": file_url,
        "downloaded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "content_type": content_type,
        "size": len(payload),
        "sha256": sha256,
        "path": str(path),
        "usage": "local technical testing only; do not commit or redistribute",
    }
    (target_dir / "download.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    (target_dir / "sources.json").write_text(json.dumps({"sources": [record]}, ensure_ascii=False, indent=2), encoding="utf-8")
    readme = target_dir / "README.md"
    if not readme.exists():
        readme.write_text("# External test drawings\n\nDownloaded PDFs are local test inputs only and are ignored by Git.\n", encoding="utf-8")
    print(f"Downloaded {path}")
    print(f"SHA-256 {sha256}")
    return 0


def _read_url(url: str, max_bytes: int) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "GongzhiReviewLocalTest/0.1"})
    with urllib.request.urlopen(request, timeout=30) as response:
        data = response.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise RuntimeError("response exceeded size limit")
    return data


def _pdf_links(html: str) -> list[str]:
    links = re.findall(r'href=["\']([^"\']+\.pdf)["\']', html, flags=re.IGNORECASE)
    return list(dict.fromkeys(links))


def _choose_link(links: list[str]) -> str | None:
    preferred = ["a102", "a101", "first", "floor", "plan"]
    for link in links:
        lower = link.lower()
        if any(token in lower for token in preferred):
            return link
    return links[0] if links else None


def _download_pdf(url: str) -> tuple[bytes, str]:
    request = urllib.request.Request(url, headers={"User-Agent": "GongzhiReviewLocalTest/0.1"})
    with urllib.request.urlopen(request, timeout=60) as response:
        content_type = response.headers.get("Content-Type", "")
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise RuntimeError("PDF exceeded size limit")
    if "pdf" not in content_type.lower() and not data.startswith(b"%PDF"):
        raise RuntimeError(f"unexpected content type: {content_type}")
    return data, content_type


if __name__ == "__main__":
    raise SystemExit(main())
