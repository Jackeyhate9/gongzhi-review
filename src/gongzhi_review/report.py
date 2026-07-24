from __future__ import annotations

import html
import zipfile
from collections import Counter
from pathlib import Path
from uuid import uuid4
from xml.sax.saxutils import escape

from jinja2 import Template

from .llm import get_provider
from .models import ProjectState, RuleDefinition


DISCLAIMER = (
    "AI 检测结果仅作为设计校核与人工审图辅助，最终结论应由具备相应资格的专业人员确认。"
    "当前规则为 MVP 演示规则，不等同于正式规范条文。"
)


TEMPLATE = Template(
    """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <title>{{ project.name }} - Review Report</title>
  <style>
    body { font-family: Arial, "Microsoft YaHei", sans-serif; margin: 32px; color: #172033; }
    h1, h2 { margin-bottom: 8px; }
    .notice { border-left: 4px solid #b45309; background: #fff7ed; padding: 12px; margin: 16px 0; }
    table { border-collapse: collapse; width: 100%; margin-top: 12px; }
    th, td { border: 1px solid #d5dbe5; padding: 8px; text-align: left; vertical-align: top; }
    th { background: #eef2f7; }
    .critical { color: #b91c1c; font-weight: bold; }
    .high { color: #c2410c; font-weight: bold; }
    .medium { color: #a16207; }
    .low, .info { color: #475569; }
    .evidence-img { width: 220px; border: 1px solid #cbd5e1; display: block; margin-top: 6px; }
  </style>
</head>
<body>
  <h1>工智审图 Gongzhi Review - AI 辅助审图报告</h1>
  <p>项目：{{ project.name }}</p>
  <div class="notice">{{ disclaimer }}</div>

  <h2>审查摘要</h2>
  <p>{{ report_summary }}</p>
  <p>图纸：{{ project.drawings|length }}；对象：{{ project.objects|length }}；规则：{{ rules|length }}；问题：{{ project.issues|length }}。</p>
  <p>等级统计：{{ severity_counts }}</p>

  <h2>图纸范围</h2>
  <table><tr><th>专业</th><th>图名</th><th>图号</th><th>AI 抽取</th><th>文件</th></tr>
  {% for d in project.drawings %}
  <tr>
    <td>{{ d.discipline }}</td>
    <td>{{ d.title }}</td>
    <td>{{ d.sheet_number or "缺失" }}</td>
    <td>
      {% if d.ai_classification %}专业：{{ d.ai_classification.discipline }} / {{ d.ai_classification.confidence }}<br>{% endif %}
      {% if d.title_block %}图号：{{ d.title_block.sheet_number or "未抽取" }}；比例：{{ d.title_block.scale or "未抽取" }}{% endif %}
    </td>
    <td>{{ d.file_path }}</td>
  </tr>
  {% endfor %}
  </table>

  <h2>执行规则</h2>
  <table><tr><th>规则</th><th>名称</th><th>边界说明</th></tr>
  {% for r in rules %}
  <tr><td>{{ r.rule_id }}</td><td>{{ r.name }}</td><td>{{ r.disclaimer }}</td></tr>
  {% endfor %}
  </table>

  <h2>问题详情</h2>
  <table><tr><th>ID</th><th>等级</th><th>问题</th><th>规则</th><th>图纸</th><th>定位</th><th>状态</th><th>证据与 AI 辅助核验</th></tr>
  {% for i in project.issues %}
  <tr>
    <td>{{ i.issue_id }}</td>
    <td class="{{ i.severity }}">{{ i.severity }}</td>
    <td>{{ i.title }}<br>{{ i.description }}{% if i.ai_explanation %}<br><strong>AI 解释：</strong>{{ i.ai_explanation.summary }}<br><strong>复核建议：</strong>{{ i.ai_explanation.recommendation }}{% endif %}</td>
    <td>{{ i.rule_id }}</td>
    <td>{{ ", ".join(i.drawing_refs) }}</td>
    <td>{{ i.location.bbox }}</td>
    <td>{{ i.review_status }}</td>
    <td>{% for e in i.evidence %}{{ e.note }} {{ e.bbox }}{% if e.ai_verification %}<br>视觉核验：{{ e.ai_verification.verdict }} / 置信度 {{ e.ai_verification.confidence }}<br>{{ e.ai_verification.recommendation }}{% endif %}{% if e.file %}<br><img class="evidence-img" src="/{{ e.file }}" alt="Evidence {{ e.evidence_id }}">{% endif %}{% if e.region_file %}<br>区域切片：{{ e.region_file }}{% endif %}{% endfor %}</td>
  </tr>
  {% endfor %}
  </table>
</body>
</html>"""
)


def _replace_report_file(temp_path: Path, output_path: Path) -> Path:
    try:
        temp_path.replace(output_path)
    except OSError:
        if output_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass
            return output_path
        raise
    return output_path


def render_report(project: ProjectState, rules: list[RuleDefinition], output_path: Path) -> Path:
    counts = Counter(issue.severity for issue in project.issues)
    summary = get_provider().report_summary(len(project.issues)).summary
    html_text = TEMPLATE.render(project=project, rules=rules, severity_counts=dict(counts), disclaimer=DISCLAIMER, report_summary=summary)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html_text, encoding="utf-8")
    project.report_path = str(output_path.as_posix())
    return output_path


def _report_lines(project: ProjectState, rules: list[RuleDefinition]) -> list[str]:
    counts = Counter(issue.severity for issue in project.issues)
    lines = [
        "工智审图 Gongzhi Review - AI 辅助审图报告",
        f"项目：{project.name}",
        DISCLAIMER,
        get_provider().report_summary(len(project.issues)).summary,
        "",
        f"图纸：{len(project.drawings)}",
        f"对象：{len(project.objects)}",
        f"执行规则：{len(rules)}",
        f"发现问题：{len(project.issues)}",
        f"等级统计：{dict(counts)}",
        "",
        "图纸：",
    ]
    for drawing in project.drawings:
        lines.append(f"- {drawing.discipline} | {drawing.title or drawing.drawing_id} | {drawing.sheet_number or '缺失'}")
        if drawing.ai_classification:
            lines.append(
                f"  AI专业分类：{drawing.ai_classification.get('discipline')} / "
                f"{drawing.ai_classification.get('confidence')}"
            )
        if drawing.title_block:
            lines.append(
                f"  标题栏抽取：图号={drawing.title_block.get('sheet_number') or '未抽取'}；"
                f"比例={drawing.title_block.get('scale') or '未抽取'}；版本={drawing.title_block.get('version') or '未抽取'}"
            )
    lines.extend(["", "问题："])
    for issue in project.issues:
        lines.append(f"- [{issue.severity}] {issue.title} ({issue.rule_id})")
        lines.append(f"  状态：{issue.review_status}；图纸：{', '.join(issue.drawing_refs)}；定位：{issue.location.bbox}")
        if issue.ai_explanation:
            lines.append(f"  AI解释：{issue.ai_explanation.get('summary', '')}")
            lines.append(f"  复核建议：{issue.ai_explanation.get('recommendation', '')}")
        lines.append(f"  证据数量：{len(issue.evidence)}")
        for evidence in issue.evidence:
            if evidence.region_file:
                lines.append(f"  区域切片：{evidence.region_file}")
            if evidence.ai_verification:
                lines.append(
                    f"  视觉核验：{evidence.ai_verification.get('verdict')} / "
                    f"{evidence.ai_verification.get('confidence')}；{evidence.ai_verification.get('recommendation', '')}"
                )
    lines.extend(["", "执行演示规则："])
    for rule in rules:
        lines.append(f"- {rule.rule_id}: {rule.name}; {rule.disclaimer}")
    return lines


def render_pdf_report(project: ProjectState, rules: list[RuleDefinition], output_path: Path) -> Path:
    import fitz

    font_file = next(
        (
            path
            for path in [
                Path("C:/Windows/Fonts/msyh.ttc"),
                Path("C:/Windows/Fonts/simhei.ttf"),
                Path("C:/Windows/Fonts/simsun.ttc"),
            ]
            if path.exists()
        ),
        None,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    y = 54
    line_height = 13
    margin_x = 48
    max_chars = 92

    def add_line(text: str) -> None:
        nonlocal page, y
        safe = text if font_file else text.encode("latin-1", "replace").decode("latin-1")
        chunks = [safe[i : i + max_chars] for i in range(0, len(safe), max_chars)] or [""]
        for chunk in chunks:
            if y > 800:
                page = doc.new_page(width=595, height=842)
                y = 54
            if font_file:
                page.insert_text(
                    (margin_x, y),
                    chunk,
                    fontsize=9,
                    fontname="gongzhi-cjk",
                    fontfile=str(font_file),
                    color=(0.08, 0.12, 0.2),
                )
            else:
                page.insert_text((margin_x, y), chunk, fontsize=9, fontname="helv", color=(0.08, 0.12, 0.2))
            y += line_height

    for line in _report_lines(project, rules):
        add_line(line)
    if font_file:
        doc.subset_fonts()
    temp_path = output_path.with_name(f".{output_path.name}.{uuid4().hex}.tmp")
    doc.save(temp_path, garbage=4, deflate=True)
    doc.close()
    return _replace_report_file(temp_path, output_path)


def _docx_paragraph(text: str, style: str | None = None) -> str:
    style_xml = f'<w:pStyle w:val="{style}"/>' if style else ""
    return f"<w:p><w:pPr>{style_xml}</w:pPr><w:r><w:t>{escape(text)}</w:t></w:r></w:p>"


def render_docx_report(project: ProjectState, rules: list[RuleDefinition], output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    paragraphs = [_docx_paragraph("工智审图 Gongzhi Review - AI 辅助审图报告", "Title")]
    for line in _report_lines(project, rules):
        if line == "工智审图 Gongzhi Review - AI 辅助审图报告":
            continue
        paragraphs.append(_docx_paragraph(line))
    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body>"
        + "".join(paragraphs)
        + '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr>'
        "</w:body></w:document>"
    )
    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/>'
        '<w:rPr><w:b/><w:sz w:val="32"/></w:rPr></w:style>'
        "</w:styles>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
        "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        "</Relationships>"
    )
    doc_rels = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        "</Relationships>"
    )
    temp_path = output_path.with_name(f".{output_path.name}.{uuid4().hex}.tmp")
    with zipfile.ZipFile(temp_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("word/document.xml", document_xml)
        zf.writestr("word/styles.xml", styles_xml)
        zf.writestr("word/_rels/document.xml.rels", doc_rels)
    return _replace_report_file(temp_path, output_path)
