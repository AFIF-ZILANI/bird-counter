# Bird Counter Server

Counts birds during vaccination, using a camera and a MacBook instead of counting
by hand. An internal tool for our own farm.

Birds are vaccinated one by one (about 100 in 3 minutes), then thrown. They land
and run away. The program follows each bird in the video and counts it when it
runs across a line.

## Status

| Part | State |
|---|---|
| Count from a recorded video | Works in tests; **not yet tried on real birds** |
| Count live from the phone | Works in tests; **not yet tried on a real phone or birds** |
| Accuracy check against a hand count | Waiting for a farm video |

The accuracy target is within 1 bird per 100 of a careful hand count. Until that
is measured, do not rely on the totals.

## How it counts

```
vaccinating     landing area        | LINE |     far side
    you     --> bird lands, runs    |  --> |  +1
                                    |  <-- |  -1
```

| What the bird does | Count |
|---|---|
| Runs forward | 1 |
| Runs forward, comes back | 0 |
| Runs forward, comes back, goes forward again | 1 |
| Stands on the line | No change |

A YOLO model finds the birds and a tracker (ByteTrack) gives each one an ID while
it is in view. A bird that leaves the picture may return with a new ID. The total
is still right, as long as the camera sees each crossing.

## Setup

Needs a Mac and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/AFIF-ZILANI/bird-counter-server.git
cd bird-counter-server/laptop
uv sync
```

The first count needs internet to download the model (about 42 MB). After that it
works offline.

## Counting live

The phone is the camera, using the **Count birds** page in
[ZFarm Executor](https://github.com/AFIF-ZILANI/zfarm-executor). The laptop counts.
Both must be on the same Wi-Fi. No internet is needed.

```bash
cd laptop
uv run live.py
```

1. Open http://localhost:8765 on the laptop. It shows a QR code.
2. On the phone, open **Count birds** and scan the code. It is remembered for next time.
3. Aim the phone. On the laptop, click **Draw the line**: one end, the other end,
   then the side the birds run to. The line is remembered too.
4. Press **Start counting** on the phone, and **Stop counting** at the end.

The phone keeps the history. The laptop keeps each video and result in
`laptop/sessions/`.

- **If macOS asks** whether Python may accept incoming connections, choose Allow, or
  the phone cannot connect.
- **"Not reliable"** means the picture stopped for more than a second or the
  connection dropped, so birds may have been missed.
- **If the laptop's address changes**, scan the QR code again.
- The phone needs the pairing code in the QR. The page itself opens only on the laptop.

## Recording a video

- Fix the phone on a stand, high up and looking down. Do not move it.
- Birds must land **before** the line, then run across it. A bird first seen
  beyond the line is not counted.
- Use boards or netting so birds cannot go around the line.
- Leave space after the line, so birds do not crowd on it.
- To check accuracy, count the same birds carefully by hand.

## Counting a recorded video

From the `laptop` folder:

```bash
uv run count_video.py ../farm.mp4
```

1. The first frame opens. Click both ends of the line.
2. Click anywhere on the far side, where the birds run to. Esc cancels.
3. The total is printed, and `farm-counted.mp4` is saved beside the video. It
   shows each bird's box and ID, the line and the running total.

| Option | Use |
|---|---|
| `--line X1 Y1 X2 Y2 FARX FARY` | Reuse a line; each run prints its own |
| `--model yolo26n.pt` | Another model. `n` is faster, the default `yolo26m.pt` is larger |
| `--margin 0.02` | How far past the line a bird must go to count, as a fraction of the picture |

Videos and model files are not stored in Git, because they are large.

## Files

| File | Purpose |
|---|---|
| `laptop/counting.py` | The counting rule |
| `laptop/count_video.py` | Finds and follows birds in a video, and draws the result |
| `laptop/live.py`, `live.html` | Receives the phone's video, counts live, shows the laptop page |
| `laptop/test_*.py` | Tests |
| `docs/superpowers/specs/` | Design and the reasons behind it |
| `docs/superpowers/plans/` | Build plans |

## Tests

```bash
cd laptop
uv run pytest
```

## Next steps

1. Measure accuracy on a farm video. Train the model on our birds if it misses any.
2. Full trial on the farm, with a hand count alongside.

## License

This project's code is licensed under [Apache 2.0](LICENSE).

It uses [Ultralytics YOLO](https://github.com/ultralytics/ultralytics), which has
its own license, AGPL-3.0. Its code and models are not included here, but its
terms apply if you share the combined program or offer it as a network service.
