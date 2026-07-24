from pathlib import Path

from gongzhi_review.models import ProjectState
from gongzhi_review.store import ProjectStore


def test_project_store_saves_lists_and_loads_active(tmp_path: Path):
    store = ProjectStore(tmp_path / "projects", tmp_path / "active.json")
    first = ProjectState(project_id="p1", name="项目一")
    second = ProjectState(project_id="p2", name="项目二")

    store.save(first)
    store.save(second)

    assert store.load("p1") is not None
    assert store.load_active() is not None
    assert store.load_active().project_id == "p2"
    summaries = store.summaries()
    assert {item["project_id"] for item in summaries} == {"p1", "p2"}

