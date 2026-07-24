from pathlib import Path

import pytest

from gongzhi_review.adapters import identify_file_type, infer_discipline


def test_identify_supported_file_types():
    assert identify_file_type(Path("A-101.pdf")) == "pdf"
    assert identify_file_type(Path("电施图.dxf")) == "dxf"
    assert identify_file_type(Path("model.ifc")) == "ifc"


def test_reject_unsupported_file_type():
    with pytest.raises(ValueError):
        identify_file_type(Path("notes.txt"))


def test_infer_discipline_from_filename_or_override():
    assert infer_discipline("architecture_plan.svg") == "architecture"
    assert infer_discipline("S-PLAN-001.dxf") == "structure"
    assert infer_discipline("电气平面图.pdf") == "electrical"
    assert infer_discipline("whatever.pdf", "architecture") == "architecture"

