# Bird counter

Counts birds as they run across a line after vaccination.
Forward is +1, coming back is -1. Design: `docs/superpowers/specs/`.

Stage 1 (now): count from a recorded video, to check accuracy against a hand count.

## Recording

- Fix the phone on a stand, high, looking down. Do not move it while recording.
- Birds must land before the line, then run across it.
- Use boards or netting so birds cannot go around the line.
- Count the same birds carefully by hand.

## Counting

    cd laptop
    uv run count_video.py ../farm.mp4

Click both ends of the line, then anywhere on the far side (where birds run to).
It prints the total and saves `farm-counted.mp4` beside the video, showing every
box, ID and the running total. To reuse the same line, add the printed `--line ...`.

The first run needs internet once to download the model.

## Tests

    cd laptop && uv run pytest
