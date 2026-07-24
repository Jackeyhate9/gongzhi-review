from gongzhi_review.geometry import bbox_distance, bbox_intersects


def test_bbox_intersection_and_distance():
    assert bbox_intersects([0, 0, 10, 10], [5, 5, 12, 12])
    assert not bbox_intersects([0, 0, 10, 10], [11, 11, 12, 12])
    assert bbox_distance([0, 0, 10, 10], [10, 0, 20, 10]) == 10

