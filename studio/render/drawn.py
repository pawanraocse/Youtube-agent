"""Cutaways drawn in code: an HTML page's `render(t)`, captured frame by frame (Task 10).

The idea is Lemo-Opuscar's (09-LANDSCAPE.md row S55, MIT): no generative video, so no GPU and
no crash risk on this box. The page is ours. It defines `window.render(t, params)`, which
draws the frame at `t` seconds synchronously (or returns a promise) and depends on nothing
but its arguments, so the same page and params always give the same clip.

Chrome is driven over its DevTools pipe (`--remote-debugging-pipe`: JSON messages ending in
a NUL byte on fds 3 and 4), which needs only the standard library. The network is switched
off before the page loads, so a page cannot fetch anything and every frame is reproducible.
"""

from __future__ import annotations

import base64
import contextlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from studio.core.config import FFMPEG

#: Bumped when the capture or the encode changes, so cached clips are redrawn.
VERSION = "1"
FPS = 30


def chrome_binary() -> str:
    """`STUDIO_CHROME`, else a Chrome on PATH, else Playwright's newest headless shell."""
    if env := os.environ.get("STUDIO_CHROME"):
        return env
    for name in ("chrome-headless-shell", "chromium", "chromium-browser", "google-chrome"):
        if found := shutil.which(name):
            return found
    shells = sorted(Path.home().glob(".cache/ms-playwright/chromium_headless_shell-*/"
                                     "chrome-headless-shell-*/chrome-headless-shell"),
                    key=lambda p: int(p.parts[-3].rsplit("-", 1)[-1]))
    if shells:
        return str(shells[-1])
    raise RuntimeError("no headless Chrome found: set STUDIO_CHROME, or install one "
                       "(e.g. `npx playwright install chromium-headless-shell`)")


class _Chrome:
    """One headless Chrome and one page, spoken to over the DevTools pipe."""

    def __init__(self, width: int, height: int) -> None:
        # A file, not a pipe: a full stderr pipe nobody reads would stall Chrome mid-capture.
        self._log = tempfile.TemporaryFile()
        to_chrome_r, self._w = os.pipe()
        self._r, from_chrome_w = os.pipe()
        # The pipe must sit on fds 3 and 4 in the child. A bash redirect puts it there (dash
        # cannot name an fd above 9);
        # preexec_fn would too, but it is unsafe under B6's thread pool.
        self._proc = subprocess.Popen(
            ["bash", "-c", f'exec "$@" 3<&{to_chrome_r} 4>&{from_chrome_w}', "bash", chrome_binary(),
             "--headless", "--remote-debugging-pipe", "--no-first-run", "--no-sandbox",
             "--disable-gpu", "--hide-scrollbars", "--mute-audio", "--disable-extensions",
             "--disable-background-networking", "--force-color-profile=srgb",
             "--allow-file-access-from-files", f"--window-size={width},{height}", "about:blank"],
            pass_fds=(to_chrome_r, from_chrome_w), stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=self._log)
        os.close(to_chrome_r)
        os.close(from_chrome_w)
        self._id, self._buf, self._session, self._events = 0, b"", None, []
        target = self.send("Target.createTarget", url="about:blank")["targetId"]
        self._session = self.send("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
        self.send("Emulation.setDeviceMetricsOverride", width=width, height=height,
                  deviceScaleFactor=1, mobile=False)
        self.send("Network.enable")
        self.send("Network.emulateNetworkConditions", offline=True, latency=0,
                  downloadThroughput=-1, uploadThroughput=-1)
        self.send("Page.enable")

    def _next(self, during: str) -> dict:
        while b"\0" not in self._buf:
            chunk = os.read(self._r, 1 << 20)
            if not chunk:
                self._log.seek(0)
                err = self._log.read().decode(errors="replace").strip()
                raise RuntimeError(f"headless Chrome exited during {during}: {err[-400:]}")
            self._buf += chunk
        raw, self._buf = self._buf.split(b"\0", 1)
        return json.loads(raw)

    def send(self, method: str, **params) -> dict:
        self._id += 1
        msg = {"id": self._id, "method": method, "params": params}
        if self._session and not method.startswith(("Target.", "Browser.")):
            msg["sessionId"] = self._session
        os.write(self._w, json.dumps(msg).encode() + b"\0")
        while True:
            reply = self._next(method)
            if reply.get("id") == self._id:
                if "error" in reply:
                    raise RuntimeError(f"Chrome {method} failed: {reply['error'].get('message')}")
                return reply.get("result", {})
            if "method" in reply:
                self._events.append(reply["method"])

    def wait_for(self, event: str | None) -> None:
        """Block until `event` arrives (or has arrived since the last wait). None only clears."""
        while event is not None and event not in self._events:
            reply = self._next(event)
            if "method" in reply:
                self._events.append(reply["method"])
        self._events.clear()

    def evaluate(self, expression: str, what: str):
        res = self.send("Runtime.evaluate", expression=expression, awaitPromise=True,
                        returnByValue=True)
        if "exceptionDetails" in res:
            ex = res["exceptionDetails"]
            raise RuntimeError(f"{what}: {ex.get('exception', {}).get('description') or ex.get('text')}")
        return res.get("result", {}).get("value")

    def close(self) -> None:
        with contextlib.suppress(Exception):
            self.send("Browser.close")
        for fd in (self._w, self._r):
            with contextlib.suppress(OSError):
                os.close(fd)
        try:
            self._proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self._proc.kill()
            self._proc.wait()
        self._log.close()


def inputs_digest(page: Path, inputs: list[str]) -> list[str]:
    """The bytes of each file the page loads, in order. Empty when the page loads none, so
    the key of a page without inputs is what it was before inputs existed."""
    from studio.core.cas import sha256_file
    return [sha256_file(Path(page).parent / name) for name in inputs]


def render_drawn(page: Path, out: Path, *, duration_ms: int, params: dict | None = None,
                 width: int = 1920, height: int = 1080) -> Path:
    """Capture `page`'s `render(t, params)` at 30 fps for `duration_ms` into an H.264 clip."""
    page = Path(page).resolve()
    if not page.is_file():
        raise RuntimeError(f"drawn shot: page not found at {page}")
    count = max(1, round(duration_ms * FPS / 1000))
    out.parent.mkdir(parents=True, exist_ok=True)
    chrome = _Chrome(width, height)
    enc = None
    try:
        chrome.wait_for(None)                    # drop anything about:blank sent
        nav = chrome.send("Page.navigate", url=page.as_uri())
        if nav.get("errorText"):
            raise RuntimeError(f"drawn shot: {page.name} did not load: {nav['errorText']}")
        chrome.wait_for("Page.loadEventFired")
        chrome.evaluate("document.fonts.ready.then(() => true)", f"{page.name} fonts")
        if chrome.evaluate("typeof window.render", page.name) != "function":
            raise RuntimeError(f"drawn shot: {page.name} defines no window.render(t, params)")
        enc = subprocess.Popen(
            FFMPEG + ["-f", "image2pipe", "-framerate", str(FPS), "-c:v", "png", "-i", "-",
                      "-c:v", "libx264", "-preset", "fast", "-tune", "animation", "-crf", "19",
                      "-profile:v", "high", "-pix_fmt", "yuv420p", "-r", str(FPS), str(out)],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        args = json.dumps(params or {})
        for n in range(count):
            chrome.evaluate(f"Promise.resolve(window.render({n / FPS}, {args})).then(() => true)",
                            f"{page.name} render(t={n / FPS:.3f})")
            shot = chrome.send("Page.captureScreenshot", format="png", fromSurface=True,
                               captureBeyondViewport=False)
            enc.stdin.write(base64.b64decode(shot["data"]))
        enc.stdin.close()
    except BaseException:
        if enc is not None:
            enc.kill()
            enc.wait()
        raise
    finally:
        chrome.close()
    err = enc.stderr.read().decode(errors="replace").strip()
    if enc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed encoding {out.name}: {err[-400:]}")
    return out


def render_still(page: Path, out: Path, *, params: dict | None = None,
                 width: int = 1280, height: int = 720) -> Path:
    """One PNG of `page`'s `render(0, params)`: a thumbnail or a poster, drawn the way a clip is."""
    page = Path(page).resolve()
    if not page.is_file():
        raise RuntimeError(f"drawn still: page not found at {page}")
    out.parent.mkdir(parents=True, exist_ok=True)
    chrome = _Chrome(width, height)
    try:
        chrome.wait_for(None)
        nav = chrome.send("Page.navigate", url=page.as_uri())
        if nav.get("errorText"):
            raise RuntimeError(f"drawn still: {page.name} did not load: {nav['errorText']}")
        chrome.wait_for("Page.loadEventFired")
        chrome.evaluate("document.fonts.ready.then(() => true)", f"{page.name} fonts")
        if chrome.evaluate("typeof window.render", page.name) != "function":
            raise RuntimeError(f"drawn still: {page.name} defines no window.render(t, params)")
        chrome.evaluate(f"Promise.resolve(window.render(0, {json.dumps(params or {})})).then(() => true)",
                        f"{page.name} render(t=0)")
        shot = chrome.send("Page.captureScreenshot", format="png", fromSurface=True,
                           captureBeyondViewport=False)
        out.write_bytes(base64.b64decode(shot["data"]))
    finally:
        chrome.close()
    return out
