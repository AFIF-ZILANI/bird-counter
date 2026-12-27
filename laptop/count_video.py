"""Count birds crossing a line in a recorded video.

uv run count_video.py farm.mp4            click the line on the first frame
uv run count_video.py farm.mp4 --line ... reuse a line printed by an earlier run
"""
import argparse
from pathlib import Path

import cv2
import torch
from ultralytics import YOLO, settings

from counting import LineCounter

BIRD = 14  # "bird" in the COCO classes the ready-made model knows
settings.update({"sync": False})  # no usage reports; this tool stays on the farm


def open_video(path):
    cap = cv2.VideoCapture(str(path))
    ok, frame = cap.read()
    if not ok:
        raise ValueError(f"Cannot read video: {path}")
    return cap, frame


class BirdFinder:
    """The model and its tracker: a frame in, {bird ID: centre} out."""

    def __init__(self, model="yolo26m.pt", class_id=BIRD):
        self._yolo = YOLO(model)
        self._class_id = class_id
        self._device = "mps" if torch.backends.mps.is_available() else "cpu"

    def find(self, frame):
        result = self._yolo.track(frame, persist=True, tracker="bytetrack.yaml",
                                  classes=[self._class_id], device=self._device, verbose=False)[0]
        boxes = result.boxes
        ids = [] if boxes.id is None else boxes.id.int().tolist()
        return {i: (x, y) for i, (x, y, _, _) in zip(ids, boxes.xywh.tolist())}, result


def line_points(line, w, h):
    """Fractions of the picture to pixels: line start, line end, a far-side point."""
    return [(line[i] * w, line[i + 1] * h) for i in (0, 2, 4)]


def draw(result, line, counter):
    picture = result.plot()
    h, w = picture.shape[:2]
    if line:
        a, b, _ = line_points(line, w, h)
        cv2.line(picture, tuple(map(int, a)), tuple(map(int, b)), (0, 0, 255), 3)
    if counter:
        text = f"{counter.total}  (+{counter.forward} -{counter.backward})"
        cv2.putText(picture, text, (20, 60), cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 0, 0), 10)
        cv2.putText(picture, text, (20, 60), cv2.FONT_HERSHEY_SIMPLEX, 2, (255, 255, 255), 4)
    return picture


def count_video(video, line, out, model="yolo26m.pt", class_id=BIRD, margin=0.02):
    """line: x1, y1, x2, y2, far_x, far_y as fractions of the picture size."""
    cap, frame = open_video(video)
    h, w = frame.shape[:2]
    counter = LineCounter(*line_points(line, w, h), margin * max(w, h))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    writer = cv2.VideoWriter(str(out), cv2.VideoWriter_fourcc(*"avc1"), fps, (w, h))
    if not writer.isOpened():
        raise ValueError(f"Cannot write video: {out}")
    finder = BirdFinder(model, class_id)
    try:
        ok = True
        while ok:
            positions, result = finder.find(frame)
            counter.update(positions)
            writer.write(draw(result, line, counter))
            ok, frame = cap.read()
    finally:
        cap.release()
        writer.release()
    return counter


def pick_line(video):
    cap, frame = open_video(video)
    cap.release()
    h, w = frame.shape[:2]
    points = []

    def click(event, x, y, *_):
        if event == cv2.EVENT_LBUTTONDOWN and len(points) < 3:
            points.append((x, y))

    title = "Click both ends of the line, then the far side. Esc = cancel"
    cv2.namedWindow(title, cv2.WINDOW_NORMAL)
    cv2.setMouseCallback(title, click)
    while len(points) < 3:
        picture = frame.copy()
        for p in points:
            cv2.circle(picture, p, 8, (0, 0, 255), -1)
        if len(points) == 2:
            cv2.line(picture, *points, (0, 0, 255), 3)
        cv2.imshow(title, picture)
        if cv2.waitKey(30) == 27:
            raise SystemExit("Cancelled.")
    cv2.destroyAllWindows()
    return [round(v, 4) for x, y in points for v in (x / w, y / h)]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Count birds crossing a line in a video.")
    p.add_argument("video", type=Path)
    p.add_argument("--line", type=float, nargs=6, metavar=("X1", "Y1", "X2", "Y2", "FARX", "FARY"))
    p.add_argument("--model", default="yolo26m.pt")
    p.add_argument("--margin", type=float, default=0.02, help="fraction of the picture size")
    args = p.parse_args()
    try:
        line = args.line or pick_line(args.video)
        print("--line", *line)
        out = args.video.with_name(args.video.stem + "-counted.mp4")
        c = count_video(args.video, line, out, args.model, margin=args.margin)
    except ValueError as e:
        raise SystemExit(f"Error: {e}")
    print(f"Total: {c.total}  (forward {c.forward}, came back {c.backward})\nCheck it: {out}")
