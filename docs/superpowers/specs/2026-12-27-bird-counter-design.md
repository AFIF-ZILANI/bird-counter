# Bird counter: design

Status: waiting for approval. Items marked **(proposed)** are the builder's calls, not yet confirmed by the owner.

## Why

Birds are counted by hand while vaccinating, and mistakes happen. This is an
internal tool for one farm. A phone films, a MacBook on the same Wi-Fi counts.

## How the work goes today

- Birds are vaccinated one by one, then thrown. They land and run away.
- About 100 birds in 3 minutes on average, 2.5 minutes at the fastest
  (one bird every 1.5 to 1.8 seconds).
- Some birds come backward, and may then go forward again.

## Goals

- Count the birds that go across a line drawn where they run after landing.
- A bird that comes back, or comes back and goes forward again, must not be
  counted twice.
- Show the live total on both phone and laptop.
- Work without internet, on local Wi-Fi only.
- **(proposed)** Accuracy target: within 1 bird per 100 of a careful hand count.

## Not in the first version (proposed)

- Connecting to the farm management app.
- Counting a loose flock, or several cameras.
- User accounts, cloud, app store release.

## What would make it a failure

- It shows a wrong total confidently, for example after the Wi-Fi dropped.

## Counting rule

    vaccinating    landing area       |  LINE  |     far side
       you     ->  bird lands, runs   |   ->   |  +1
                                      |   <-   |  -1

- Each visible bird gets an ID and is followed from frame to frame.
- Near side to far side is +1. Far side to near side is -1.
- The total is therefore the number of birds on the far side that came across:
  forward = 1; forward, back = 0; forward, back, forward = 1.
- This does not need to recognise a bird that left the picture and returned with
  a new ID. The sum is right as long as each crossing itself is seen.
- The line has a small margin on each side. A bird must clear the margin to
  count, so one standing on the line does not make the total jump.
- The total starts at 0 for each session. The line can be moved on the laptop.

## Camera setup the count depends on

- Phone fixed on a stand, high and looking down, so birds do not hide each other.
- Birds must land BEFORE the line. A bird first seen beyond it is not counted.
- The line covers the whole path. Boards or netting stop birds going around it.
- Birds must be able to clear the line. A crowd standing on it hides crossings.
- Not-yet-vaccinated birds are kept out of the area.

## Approaches considered

1. Count at the hands: large, slow bird, but hands can block the view.
2. Count after the throw, across a line: hands do not block the view, but it needs
   a clear running path and handling for birds that come back.
   **Chosen by the owner**, with the line after the landing point.
3. Count both and compare: about twice the work.

## Parts (proposed)

**MacBook program, Python**
- Receives live video, or opens a recorded video file. Same counting code for both.
- A ready-made YOLO detection model finds birds; a ready-made tracker gives IDs.
- A page in the browser shows the video, boxes, line, total, and start/stop.
- Saves each session's received video and result, so a count can be rechecked.

**Phone app, Expo**
- Enter the address shown on the laptop, or scan its QR code, then stream.
- Shows the total, connection state, and +1 / -1 correction buttons.
- Corrections are stored separately from the camera count.
- Live video uses WebRTC. This needs our own installed build of the app; it does
  not run inside the Expo Go app.

**When the connection drops**
- Both screens show a clear warning, and the session is marked "count not
  reliable" because birds may have crossed unseen.

## Order of work

1. **Test on a real recording first.** Compare the result with a hand count. If a
   ready-made model misses birds, label frames from farm video and train it.
   Do not start step 2 until the accuracy is acceptable to the owner.
2. MacBook program with live video.
3. Phone app.
4. A full trial on the farm, with a hand count alongside.

## Checks

- Automatic test of the counting rule: forward, back, forward-back-forward,
  standing on the line, two birds crossing together.
- Recorded farm videos with known hand counts, rerun after each change.

## Left to the builder

Exact model size, tracker settings, frame rate, library versions, page layout.
