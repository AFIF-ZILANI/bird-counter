# Count From Video Implementation Plan (stage 1)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A MacBook command that counts birds crossing a line in a recorded video, so accuracy can be compared with a hand count.

**Architecture:** `LineCounter` is pure logic: bird IDs and positions in, net total out. `count_video.py` feeds it from a ready-made YOLO model with ByteTrack and writes a marked-up video. Live video (stage 2) will reuse both.

**Tech Stack:** Python 3.13 via uv, ultralytics, OpenCV, pytest.

**Spec:** `docs/superpowers/specs/2026-12-27-bird-counter-design.md`

## Global Constraints

- Near to far is +1; far to near is -1; the total starts at 0.
- A bird must clear a margin on each side of the line before it counts.
- Counting works without internet once the model file is downloaded.
- Accuracy target: within 1 bird per 100 of a careful hand count.
- Phone app and live streaming are out of scope for this plan.

## Review Focus

- Bird jitters on the line: total does not change (Task 1).
- Bird first seen beyond the line: not counted (Task 1).
- Tracking drops a bird for some frames, then resumes the same ID across the line: counted once (Task 1).
- Video file missing or unreadable: clear error, never a total of 0 (Task 2).
- Line given with both ends at one point: clear error (Task 1).

### Task 1: Counting rule

**Files:** Create `laptop/pyproject.toml`, `laptop/counting.py`, `laptop/test_counting.py`

**Produces:** `LineCounter(a, b, far, margin)`, points as `(x, y)` pixels, `far` any point on the far side; `.update(positions: dict[int, tuple[float, float]]) -> int` returns the net total; `.forward`, `.backward`, `.total`.

- [ ] Write failing tests: forward = 1; forward, back = 0; forward, back, forward = 1; jitter inside margin = 0; two birds in one frame = 2; first seen beyond = 0; gap in tracking = 1; slanted line = 1; zero-length line raises `ValueError`; `far` on the line raises `ValueError`.
- [ ] Run `uv run pytest`, expect failure on import.
- [ ] Implement using signed distance from the line, remembering each ID's last cleared side.
- [ ] Run `uv run pytest`, expect all pass. Commit.

### Task 2: Count a video file

**Files:** Create `laptop/count_video.py`, `laptop/test_count_video.py`, `README.md`

**Consumes:** `LineCounter`. **Produces:** `count_video(video, line, out, model, class_id=14) -> LineCounter`; `line` is six fractions of the picture size: `x1, y1, x2, y2, far_x, far_y`. COCO class 14 is "bird".

- [ ] Write failing tests: a missing file raises `ValueError`; a generated video of a real photo cutout moving forward, back, forward gives total 1 (forward 2, backward 1) with the real model and tracker.
- [ ] Implement. Without `--line`, show the first frame and take three clicks (two line ends, then the far side), and print the matching `--line` value for reruns.
- [ ] Run `uv run pytest`, expect all pass. Inspect a frame of the output video. Commit.

### Task 3: Farm video (needs the owner's recording)

- [ ] Run on the farm video, compare with the hand count, watch the output to find why any birds were missed.
- [ ] Owner decides: accurate enough for stage 2, or label frames and train first.
