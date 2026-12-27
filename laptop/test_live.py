import asyncio
import json

import cv2
import numpy as np
import pytest
from aiohttp.test_utils import TestClient, TestServer
from aiortc import RTCConfiguration, RTCPeerConnection, RTCSessionDescription, VideoStreamTrack
from av import VideoFrame
from ultralytics.utils import ASSETS

from live import Live, make_app, valid_line

MIDDLE = [0.5, 0, 0.5, 1, 0.9, 0.5]


class Runner(VideoStreamTrack):
    """A person from the sample photo. Stands still until told to move, then forward, back, forward."""

    def __init__(self):
        super().__init__()
        person = cv2.imread(str(ASSETS / "bus.jpg"))[390:910, 40:250]
        self.person = cv2.resize(person, None, fx=0.6, fy=0.6)
        there = list(range(100, 740, 16))
        self.path = there + there[::-1] + there
        self.moving, self.step, self.freeze = False, 0, 0

    async def recv(self):
        pts, base = await self.next_timestamp()
        if self.freeze:
            await asyncio.sleep(self.freeze)
            self.freeze = 0
        if self.moving and self.step < len(self.path) - 1:
            self.step += 1
        frame = np.full((540, 960, 3), 120, np.uint8)
        h, w = self.person.shape[:2]
        x = self.path[self.step]
        frame[150:150 + h, x:x + w] = self.person
        out = VideoFrame.from_ndarray(frame, format="bgr24")
        out.pts, out.time_base = pts, base
        return out


class Phone:
    def __init__(self, client):
        self.client, self.state = client, {}
        self.pc = RTCPeerConnection(RTCConfiguration(iceServers=[]))
        self.track = Runner()
        self.pc.addTrack(self.track)
        self.channel = self.pc.createDataChannel("count")
        self.channel.on("message", lambda m: self.state.update(json.loads(m)))

    async def connect(self):
        await self.pc.setLocalDescription(await self.pc.createOffer())
        r = await self.client.post("/offer", json={"code": "good", "sdp": self.pc.localDescription.sdp})
        assert r.status == 200, await r.text()
        await self.pc.setRemoteDescription(RTCSessionDescription(**await r.json()))
        await self.until(lambda s: s.get("connected"))

    async def until(self, check, seconds=15):
        async with asyncio.timeout(seconds):
            while not check(self.state):
                await asyncio.sleep(0.05)

    def send(self, **data):
        self.channel.send(json.dumps(data))


@pytest.fixture(autouse=True)
def inside_this_mac(monkeypatch):
    """The Mac's firewall may block Python on the Wi-Fi address; tests need not depend on that."""
    monkeypatch.setattr("aioice.ice.get_host_addresses", lambda **_: ["127.0.0.1"])


@pytest.fixture(scope="module")
def loaded(tmp_path_factory):
    return Live(tmp_path_factory.mktemp("live"), model="yolo26n.pt", class_id=0)


async def open_app(live):
    client = TestClient(TestServer(make_app(live, "good")))
    await client.start_server()
    return client


@pytest.mark.asyncio
async def test_phone_to_count_and_saved_result(loaded):
    client = await open_app(loaded)
    phone = Phone(client)
    await phone.connect()

    phone.send(cmd="start")
    await asyncio.sleep(1)
    assert not phone.state["counting"], "no line yet, so it must not start"

    assert (await client.post("/line", json=MIDDLE)).status == 200
    await phone.until(lambda s: s["line"])
    async with asyncio.timeout(10):
        while not loaded.jpeg:
            await asyncio.sleep(0.05)
    phone.send(cmd="start")
    await phone.until(lambda s: s["counting"])
    assert (await client.post("/line", json=MIDDLE)).status == 409

    phone.track.moving = True
    await phone.until(lambda s: s["forward"] == 2)
    phone.send(cmd="stop", adjustment=3)
    await phone.until(lambda s: not s["counting"])
    assert (phone.state["forward"], phone.state["back"], phone.state["total"]) == (2, 1, 1)
    assert phone.state["reliable"]

    saved = json.loads(next((loaded.home / "sessions").glob("*.json")).read_text())
    assert (saved["counted"], saved["adjustment"], saved["reliable"]) == (1, 3, True)
    video = cv2.VideoCapture(str(next((loaded.home / "sessions").glob("*.mp4"))))
    assert video.get(cv2.CAP_PROP_FRAME_COUNT) > 60

    # A frozen picture marks the count, and the mark stays after the picture returns.
    phone.send(cmd="start")
    await phone.until(lambda s: s["counting"] and s["reliable"])
    phone.track.freeze = 2.5
    await phone.until(lambda s: not s["reliable"])
    await asyncio.sleep(2)
    assert phone.state["reliable"] is False

    # Losing the phone still saves the count, marked.
    await phone.pc.close()
    async with asyncio.timeout(15):
        while loaded.counting:
            await asyncio.sleep(0.05)
    assert len(list((loaded.home / "sessions").glob("*.json"))) == 2
    await client.close()


@pytest.mark.asyncio
async def test_strangers_are_refused(loaded):
    client = await open_app(loaded)
    assert (await client.post("/offer", json={"code": "bad", "sdp": "m=video"})).status == 403
    assert (await client.post("/offer", data="junk")).status == 400
    assert (await client.post("/offer", json={"code": "good", "sdp": "junk"})).status == 400
    assert (await client.get("/state", headers={"Host": "192.168.0.9:8765"})).status == 403
    assert (await client.get("/")).status == 200
    await client.close()


def test_line_check():
    assert valid_line(MIDDLE)
    for bad in (None, [], [0.5] * 6, [0, 0, 0, 1, 0, 0.5], [0, 0, 1, 1, 2, 0], ["a"] * 6):
        assert not valid_line(bad)
