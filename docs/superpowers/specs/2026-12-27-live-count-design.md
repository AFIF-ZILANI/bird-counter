# Live count: short design

Replaces the "Phone app, Expo" part of `2026-12-27-bird-counter-design.md`.

## Decided by the owner

- No new phone app. A page in the existing ZFarm Executor app.
- Keep it simple: one page to count birds, with a history of past counts.
- Not tied to vaccines or any other feature.
- Flow: open the page, connect to the laptop, start streaming, count.

## Builder's calls

- **Connect:** the laptop page shows a QR code holding its address and a pairing
  code. The phone scans it once and remembers it. The address can also be typed.
- **Stream:** WebRTC, video only, direct over the local Wi-Fi, no outside servers.
  Totals and start/stop travel on the same connection.
- **Line:** drawn on the laptop page over the live picture; remembered.
- **Start:** streaming begins on connect, so the camera can be aimed. Counting
  begins on "Start counting", which needs a line.
- **History:** kept on the phone: date, time, count, corrections, and whether the
  connection was reliable. Saved during the count, so a crash does not lose it.
- **Not reliable:** a count is marked when the connection drops or the picture
  freezes for more than 1 second. The mark never clears itself.
- **Laptop saves** each counted video and its result in `laptop/sessions/`.
- **Access:** the phone needs the pairing code; the laptop page opens only on the
  laptop itself.

## Approaches considered

- Photos taken in a loop with the app's current camera library: no new library, but
  only a few pictures a second, too slow to follow running birds.
- WebRTC (chosen): smooth video, but needs a real build instead of Expo Go. The
  library is loaded only on this page, so the rest still runs in Expo Go.

## Not included

Server storage of counts, link to houses or vaccines, automatic reconnect.
