"""Record a local, headless GREENPULSE product walkthrough to MP4.

The script uses the running local app/API, refuses to run on shifts containing
completed trips, and restores point/vehicle settings in a finally block.
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np
import requests
import websockets
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "experiments" / "greenpulse_demo.mp4"
WEB = "http://127.0.0.1:5173"
API = "http://127.0.0.1:8000/api"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
CDP_PORT = 9222
W, H, FPS = 1600, 1000, 24


class CDP:
    def __init__(self, ws):
        self.ws = ws
        self.seq = 0

    async def call(self, method, params=None):
        self.seq += 1
        call_id = self.seq
        await self.ws.send(json.dumps({"id": call_id, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(await self.ws.recv())
            if msg.get("id") == call_id:
                if "error" in msg:
                    raise RuntimeError(f"CDP {method}: {msg['error']}")
                return msg.get("result", {})

    async def js(self, expression):
        result = await self.call("Runtime.evaluate", {"expression": expression, "awaitPromise": True, "returnByValue": True})
        if result.get("exceptionDetails"):
            raise RuntimeError(result["exceptionDetails"].get("text", "Browser script failed"))
        return result.get("result", {}).get("value")

    async def screenshot(self):
        result = await self.call("Page.captureScreenshot", {"format": "png", "captureBeyondViewport": False})
        raw = base64.b64decode(result["data"])
        return cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)


def caption(frame, title, subtitle):
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    image = Image.fromarray(rgb)
    draw = ImageDraw.Draw(image, "RGBA")
    draw.rectangle((0, 0, W, 68), fill=(11, 17, 18, 228))
    draw.rectangle((0, 0, 7, 68), fill=(65, 202, 130, 255))
    font_path = r"C:\Windows\Fonts\segoeui.ttf"
    title_font = ImageFont.truetype(font_path, 24)
    sub_font = ImageFont.truetype(font_path, 14)
    draw.text((30, 10), title, fill=(236, 247, 241, 255), font=title_font)
    draw.text((32, 42), subtitle, fill=(139, 177, 157, 255), font=sub_font)
    return cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)


def append_scene(writer, frame, title, subtitle, seconds=4):
    frame = cv2.resize(frame, (W, H), interpolation=cv2.INTER_AREA)
    frame = caption(frame, title, subtitle)
    for _ in range(FPS * seconds):
        writer.write(frame)


async def record():
    if not EDGE.exists():
        raise RuntimeError(f"Microsoft Edge was not found at {EDGE}")
    points = requests.get(f"{API}/points", timeout=5).json()
    vehicles = requests.get(f"{API}/vehicles", timeout=5).json()
    shift = requests.get(f"{API}/shift", timeout=5).json()
    if shift.get("completed"):
        raise RuntimeError("Demo recording is disabled for a shift with completed trips; no completed operation will be touched.")
    snapshot = {"points": points, "vehicles": vehicles}
    browser_dir = tempfile.mkdtemp(prefix="greenpulse-headless-")
    proc = subprocess.Popen([
        str(EDGE), "--headless=new", "--disable-gpu", "--no-first-run",
        "--disable-features=msEdgeFirstRunExperience", "--hide-scrollbars",
        "--remote-debugging-address=127.0.0.1", f"--remote-debugging-port={CDP_PORT}",
        "--remote-allow-origins=*", f"--user-data-dir={browser_dir}",
        f"--window-size={W},{H}", "about:blank",
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    writer = None
    changed = False
    try:
        deadline = time.time() + 25
        version = None
        while time.time() < deadline:
            try:
                version = requests.get(f"http://127.0.0.1:{CDP_PORT}/json/version", timeout=1).json()
                break
            except requests.RequestException:
                await asyncio.sleep(.25)
        if not version:
            raise RuntimeError("Headless browser did not start")
        tabs = requests.get(f"http://127.0.0.1:{CDP_PORT}/json", timeout=2).json()
        page = next(tab for tab in tabs if tab.get("type") == "page")
        async with websockets.connect(page["webSocketDebuggerUrl"], max_size=16_000_000) as ws:
            cdp = CDP(ws)
            await cdp.call("Page.enable")
            await cdp.call("Runtime.enable")
            await cdp.call("Emulation.setDeviceMetricsOverride", {"width": W, "height": H, "deviceScaleFactor": 1, "mobile": False})
            await cdp.call("Page.navigate", {"url": WEB})
            await asyncio.sleep(2.5)
            title = await cdp.js("document.title")
            if not title or "GREENPULSE" not in title.upper():
                raise RuntimeError(f"Expected GREENPULSE frontend, found title: {title!r}")
            writer = cv2.VideoWriter(str(OUTPUT), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
            if not writer.isOpened():
                raise RuntimeError("MP4 encoder could not open output file")

            await cdp.js("document.querySelector('.full-button')?.click()")
            await asyncio.sleep(1.5)
            baseline = requests.post(f"{API}/optimize", timeout=10).json()
            changed = True
            append_scene(writer, await cdp.screenshot(), "GREENPULSE | SHIFT OVERVIEW", f"Live control case · {baseline['objective']['urgent_count']} priority points · {baseline['total_mass_kg']} kg", 4)

            await cdp.js("[...document.querySelectorAll('aside nav button')].find(b=>b.textContent.trim()==='Map')?.click()")
            await asyncio.sleep(.8)
            append_scene(writer, await cdp.screenshot(), "ENTERPRISE DISPATCH MAP", "Schematic assignment view · no geographic coordinates are invented", 4)

            await cdp.js("[...document.querySelectorAll('aside nav button')].find(b=>b.textContent.trim()==='Simulation')?.click()")
            await asyncio.sleep(.8)
            append_scene(writer, await cdp.screenshot(), "SIMULATION CONTROLS", "Per-trip delay · vehicle availability · live replanning", 4)

            await cdp.js("[...document.querySelectorAll('button')].find(b=>b.textContent.includes('Run full demo'))?.click()")
            deadline = time.time() + 20
            while time.time() < deadline:
                message = await cdp.js("document.querySelector('.notice')?.innerText||''")
                if "Demo complete" in (message or ""):
                    break
                await asyncio.sleep(.3)
            else:
                raise RuntimeError(f"Demo did not finish; last status: {message!r}")
            result = await cdp.js("document.querySelector('.demo-results')?.innerText||''")
            append_scene(writer, await cdp.screenshot(), "DISRUPTION & RE-OPTIMIZATION", (result or "Traffic delay followed by vehicle outage").replace("\n", " · ")[:170], 5)

            await cdp.js("[...document.querySelectorAll('aside nav button')].find(b=>b.textContent.trim()==='Analytics')?.click()")
            await asyncio.sleep(1.5)
            append_scene(writer, await cdp.screenshot(), "ALGORITHM COMPARISON", "Same benchmark inputs · exact joint search checked against exhaustive reference", 5)

            await cdp.js("[...document.querySelectorAll('aside nav button')].find(b=>b.textContent.trim()==='Simulation')?.click()")
            await asyncio.sleep(.5)
            # Restore through the local API without opening a confirmation dialog.
            requests.put(f"{API}/points", json=snapshot["points"], timeout=5).raise_for_status()
            for vehicle in snapshot["vehicles"]:
                requests.put(f"{API}/vehicles/{vehicle['id']}", json=vehicle, timeout=5).raise_for_status()
            await cdp.js("sessionStorage.removeItem('greenpulse-demo');location.reload()")
            await asyncio.sleep(1.5)
            await cdp.js("document.querySelector('.full-button')?.click()")
            await asyncio.sleep(1.2)
            append_scene(writer, await cdp.screenshot(), "DEMO RESET", "Original point and vehicle settings restored · event history retained", 3)
    finally:
        if writer:
            writer.release()
        if changed:
            # Guarantee restoration even if a browser navigation or capture fails.
            try:
                requests.put(f"{API}/points", json=snapshot["points"], timeout=5).raise_for_status()
                for vehicle in snapshot["vehicles"]:
                    requests.put(f"{API}/vehicles/{vehicle['id']}", json=vehicle, timeout=5).raise_for_status()
            except Exception as error:
                print(f"WARNING: restoring original inputs failed: {error}")
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    asyncio.run(record())
    capture = cv2.VideoCapture(str(OUTPUT))
    ok, frame = capture.read()
    frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = capture.get(cv2.CAP_PROP_FPS)
    capture.release()
    if not ok or frame_count < 100:
        raise SystemExit("MP4 verification failed")
    print(f"Recorded {OUTPUT} ({frame_count} frames at {fps:g} fps; {frame_count/fps:.1f} sec)")
