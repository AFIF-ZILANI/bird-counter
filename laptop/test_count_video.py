import cv2
import numpy as np
import pytest
from ultralytics.utils import ASSETS

from count_video import count_video

MIDDLE = (0.5, 0, 0.5, 1, 0.9, 0.5)


def test_missing_video_is_an_error_not_zero(tmp_path):
    with pytest.raises(ValueError):
        count_video(tmp_path / "nope.mp4", MIDDLE, tmp_path / "out.mp4")


def test_forward_back_forward_with_real_model(tmp_path):
    """Uses a person from the sample photo: no bird picture ships with the model."""
    person = cv2.resize(cv2.imread(str(ASSETS / "bus.jpg"))[390:910, 40:250], None, fx=0.6, fy=0.6)
    h, w = person.shape[:2]
    video = tmp_path / "in.mp4"
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"avc1"), 30, (960, 540))
    there = list(range(100, 740, 16))
    for x in there + there[::-1] + there:
        frame = np.full((540, 960, 3), 120, np.uint8)
        frame[150:150 + h, x:x + w] = person
        writer.write(frame)
    writer.release()

    c = count_video(video, MIDDLE, tmp_path / "out.mp4", model="yolo26n.pt", class_id=0)
    assert (c.forward, c.backward, c.total) == (2, 1, 1)
