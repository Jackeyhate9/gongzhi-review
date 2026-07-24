from gongzhi_review.models import EngineeringObject, Issue


def test_engineering_object_schema_accepts_demo_object():
    obj = EngineeringObject.model_validate(
        {
            "object_id": "o1",
            "project_id": "p1",
            "drawing_id": "d1",
            "discipline": "architecture",
            "object_type": "door",
            "label": "D1",
            "geometry": {"type": "bbox", "coordinates": [0, 0, 1, 1]},
            "bbox": [0, 0, 1, 1],
            "source": {"file": "x.svg", "parser": "demo", "confidence": 1},
        }
    )
    assert obj.object_type == "door"

