"""Count birds live from the phone's camera, over the farm Wi-Fi.

uv run live.py      then open http://localhost:8765 on this laptop
"""
import argparse
import asyncio
import hmac
import json
import os
import queue
import secrets
import socket
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
import segno
from aiohttp import web
from aiortc import RTCConfiguration, RTCPeerConnection, RTCSessionDescription

from count_video import BIRD, BirdFinder, draw, line_points
from counting import LineCounter

HERE = Path(__file__).parent
PORT = 8765
LONG_SIDE = 1280  # every frame is scaled to this; phones send smaller pictures while Wi-Fi settles
FREEZE = 1.0  # seconds without a counted picture before a count is marked not reliable
GONE = 10.0  # seconds without a picture before the phone is treated as disconnected
MARGIN = 0.02


class Live:
    """One phone at a time. Frames and start/stop go through one queue to one thread, so they stay in order."""

    def __init__(self, home=HERE, model="yolo26m.pt", class_id=BIRD):
        self.home = home
        self.finder = BirdFinder(model, class_id)
        self.finder.find(np.zeros((720, 1280, 3), np.uint8))  # load now, not on the first bird
        saved = home / ".line.json"
        self.line = json.loads(saved.read_text()) if saved.exists() else None
        self.jobs = queue.Queue()
        self.pc = self.channel = None
        self.size = None
        self.jpeg = None
        self.last_frame = 0.0
        self.last_counted = 0.0
        self.counter = None
        self.counting = False
        self.reliable = True
        self.started = self.recorder = self.path = None
        threading.Thread(target=self._work, daemon=True).start()

    # --- counting thread ---

    def _work(self):
        while True:
            job = self.jobs.get()
            try:
                job() if callable(job) else self._frame(job)
            except Exception as e:  # one bad picture must not end the count, but it must be known
                self.reliable = False
                print(f"Problem while counting: {e!r}")

    def _frame(self, frame):
        h, w = frame.shape[:2]
        if self.size is None:
            scale = LONG_SIDE / max(w, h)
            self.size = (round(w * scale / 2) * 2, round(h * scale / 2) * 2)
        frame = cv2.resize(frame, self.size)
        if self.counting:
            self.recorder.write(frame)  # every picture is saved, even ones skipped below
        if not self.jobs.empty():
            return  # behind: go straight to the newest picture
        positions, result = self.finder.find(frame)
        now = time.monotonic()
        if self.counting:
            if now - self.last_counted > FREEZE:
                self.reliable = False
            self.counter.update(positions)
        self.last_counted = now
        self.jpeg = cv2.imencode(".jpg", draw(result, self.line, self.counter))[1].tobytes()

    def _start(self):
        if self.counting or not self.line or not self.size:
            return
        w, h = self.size
        self.started = datetime.now()
        folder = self.home / "sessions"
        folder.mkdir(exist_ok=True)
        self.path = folder / f"{self.started:%Y-%m-%d_%H-%M-%S}.mp4"
        # ponytail: saved at a fixed 30 a second, so playback runs fast if the phone sent fewer
        self.recorder = cv2.VideoWriter(str(self.path), cv2.VideoWriter_fourcc(*"avc1"), 30, self.size)
        self.counter = LineCounter(*line_points(self.line, w, h), MARGIN * max(w, h))
        self.reliable = self.recorder.isOpened()
        self.last_counted = time.monotonic()
        self.counting = True

    def _stop(self, adjustment=0, lost=False):
        if not self.counting:
            return
        if lost or time.monotonic() - self.last_counted > FREEZE:
            self.reliable = False
        try:
            self.recorder.release()
            self.path.with_suffix(".json").write_text(json.dumps({
                "started": self.started.isoformat(timespec="seconds"),
                "ended": datetime.now().isoformat(timespec="seconds"),
                "counted": self.counter.total,
                "forward": self.counter.forward,
                "came_back": self.counter.backward,
                "adjustment": adjustment,
                "reliable": self.reliable,
                "line": self.line,
            }, indent=2))
        finally:
            self.counting = False  # last, so "stopped" also means "saved"

    def _set_line(self, line):
        if not self.counting:
            self.line = line
            self.counter = None
            (self.home / ".line.json").write_text(json.dumps(line))

    # --- phone and page ---

    def state(self):
        c = self.counter
        return {
            "connected": self.pc is not None,
            "counting": self.counting,
            "line": self.line is not None,
            "total": c.total if c else 0,
            "forward": c.forward if c else 0,
            "back": c.backward if c else 0,
            "reliable": self.reliable,
        }

    def command(self, message):
        try:
            data = json.loads(message)
            if data["cmd"] == "start":
                self.jobs.put(self._start)
            elif data["cmd"] == "stop":
                adjustment = int(data.get("adjustment", 0))
                self.jobs.put(lambda: self._stop(adjustment))
        except (ValueError, KeyError, TypeError):
            print("Ignored a message this version does not understand.")

    async def connect(self, offer):
        await self.disconnect()
        # No iceServers: the default would ask a server on the internet, and the farm may have none.
        pc = RTCPeerConnection(RTCConfiguration(iceServers=[]))

        @pc.on("datachannel")
        def on_channel(channel):
            self.channel = channel
            channel.on("message", self.command)

        @pc.on("track")
        def on_track(track):
            if track.kind == "video":
                tasks.append(asyncio.ensure_future(self._receive(pc, track)))

        tasks = pc.tasks = []
        try:
            await pc.setRemoteDescription(offer)
            await pc.setLocalDescription(await pc.createAnswer())
        except Exception:
            await pc.close()
            raise
        self.last_frame = time.monotonic()
        self.pc = pc
        return pc.localDescription

    async def _receive(self, pc, track):
        try:
            while True:
                frame = await track.recv()
                if pc is not self.pc:
                    return
                self.last_frame = time.monotonic()
                self.jobs.put(frame.to_ndarray(format="bgr24"))
        except Exception:  # the phone stopped sending
            if pc is self.pc:
                await self.disconnect()

    async def disconnect(self):
        pc, self.pc, self.channel = self.pc, None, None
        if pc:
            self.jobs.put(lambda: self._stop(lost=True))
            self.jobs.put(self._forget_picture)
            await pc.close()

    def _forget_picture(self):
        self.size = self.jpeg = None

    async def heartbeat(self):
        """Tells the phone the total twice a second. The phone treats silence as a lost connection."""
        while True:
            await asyncio.sleep(0.5)
            if self.pc and time.monotonic() - self.last_frame > GONE:
                await self.disconnect()
            if self.counting and time.monotonic() - self.last_counted > FREEZE:
                self.reliable = False
            if self.channel and self.channel.readyState == "open":
                self.channel.send(json.dumps(self.state()))


def pair_code(home):
    path = home / ".pair-code"
    if not path.exists():
        path.write_text(secrets.token_hex(4))
        path.chmod(0o600)
    return path.read_text().strip()


def lan_address():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))  # sends nothing; only asks which network would be used
            return s.getsockname()[0]
        except OSError:
            return None


def valid_line(line):
    if not (isinstance(line, list) and len(line) == 6):
        return False
    if not all(isinstance(v, (int, float)) and 0 <= v <= 1 for v in line):
        return False
    try:
        LineCounter(*line_points(line, 1, 1), 0)
        return True
    except ValueError:
        return False


@web.middleware
async def laptop_only(request, handler):
    """The network may only offer a stream, which needs the pairing code. The page stays on this laptop."""
    local = request.remote in ("127.0.0.1", "::1") and request.url.host in ("localhost", "127.0.0.1")
    if request.path != "/offer" and not local:
        raise web.HTTPForbidden(text="Open this page on the laptop itself.")
    return await handler(request)


def make_app(live, code, port=PORT):
    async def page(_):
        return web.FileResponse(HERE / "live.html")

    async def state(_):
        ip = lan_address()
        return web.json_response(live.state() | {"address": f"{ip}:{port}/{code}" if ip else None})

    async def qr(_):
        ip = lan_address()
        if not ip:
            raise web.HTTPNotFound(text="No Wi-Fi")
        svg = segno.make(f"{ip}:{port}/{code}", error="m").svg_inline(scale=7, border=4, light="#fff")
        return web.Response(text=svg, content_type="image/svg+xml")

    async def video(request):
        response = web.StreamResponse(headers={
            "Content-Type": "multipart/x-mixed-replace; boundary=frame", "Cache-Control": "no-store"})
        await response.prepare(request)
        sent = None
        while True:
            if live.jpeg and live.jpeg is not sent:
                sent = live.jpeg
                await response.write(b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + sent + b"\r\n")
            await asyncio.sleep(0.03)

    async def set_line(request):
        if request.content_type != "application/json" or not valid_line(line := await request.json()):
            raise web.HTTPBadRequest(text="That line cannot be used. Draw it again.")
        if live.counting:
            raise web.HTTPConflict(text="Stop counting before moving the line.")
        live.jobs.put(lambda: live._set_line(line))
        return web.json_response({})

    async def offer(request):
        try:
            data = await request.json()
            given, sdp = str(data["code"]), str(data["sdp"])
        except (ValueError, KeyError, TypeError):
            raise web.HTTPBadRequest(text="Not a phone connection.")
        if "m=video" not in sdp:
            raise web.HTTPBadRequest(text="Not a phone connection.")
        if not hmac.compare_digest(given.encode(), code.encode()):
            raise web.HTTPForbidden(text="Wrong pairing code. Scan the code on the laptop again.")
        try:
            answer = await live.connect(RTCSessionDescription(sdp=sdp, type="offer"))
        except Exception as e:
            print(f"Could not connect the phone: {e!r}")
            raise web.HTTPBadRequest(text="The laptop could not read the phone's video offer.")
        return web.json_response({"sdp": answer.sdp, "type": answer.type})

    async def background(_):
        task = asyncio.create_task(live.heartbeat())
        yield
        task.cancel()
        await live.disconnect()
        done = asyncio.Event()  # let the counting thread finish saving
        loop = asyncio.get_running_loop()
        live.jobs.put(lambda: loop.call_soon_threadsafe(done.set))
        await done.wait()

    app = web.Application(middlewares=[laptop_only])
    app.cleanup_ctx.append(background)
    app.add_routes([
        web.get("/", page), web.get("/state", state), web.get("/qr", qr), web.get("/video", video),
        web.post("/line", set_line), web.post("/offer", offer),
    ])
    return app


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Count birds live from the phone's camera.")
    p.add_argument("--model", default="yolo26m.pt")
    args = p.parse_args()
    print("Loading the model…")
    app = make_app(Live(model=args.model), pair_code(HERE))
    subprocess.Popen(["caffeinate", "-is", "-w", str(os.getpid())])  # keep the Mac awake
    print(f"Open http://localhost:{PORT} on this laptop. Ctrl+C stops.")
    web.run_app(app, port=PORT, print=None, shutdown_timeout=2)
