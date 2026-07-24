from pathlib import Path

from gongzhi_review import report


def test_replace_report_file_keeps_existing_when_destination_is_locked(tmp_path, monkeypatch):
    output_path = tmp_path / "demo_report.pdf"
    temp_path = tmp_path / ".demo_report.pdf.tmp"
    output_path.write_bytes(b"old-report")
    temp_path.write_bytes(b"new-report")

    def locked_replace(self: Path, target: Path) -> Path:
        raise PermissionError("locked")

    monkeypatch.setattr(Path, "replace", locked_replace)

    result = report._replace_report_file(temp_path, output_path)

    assert result == output_path
    assert output_path.read_bytes() == b"old-report"
    assert not temp_path.exists()
