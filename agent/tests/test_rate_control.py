"""Phase 2d: rate control, skip frame on overload and keyframe cooldown."""
from __future__ import annotations

import time

from remotecontrol.client import PhoneClient
from remotecontrol.host import (
    KEYFRAME_COOLDOWN_S,
    Host,
    HostConfig,
    keyframe_allowed,
    should_skip_frame,
)


def _host():
    return Host(HostConfig(
        port=0, width=640, height=360, fps=30, bitrate=1_000_000,
        capture="synthetic", injector="recording", verbose=False,
        encoder="libx264",
    ))


def test_should_skip_frame_uses_frame_period():
    assert should_skip_frame(20_000_000, 30) is False  # 20 ms < 33 ms
    assert should_skip_frame(40_000_000, 30) is True   # 40 ms > 33 ms
    assert should_skip_frame(40_000_000, 0) is False   # bad fps
    assert should_skip_frame(0, 30) is False           # no encode yet


def test_keyframe_allowed_cooldown():
    assert keyframe_allowed(100.0, 0.0) is True        # first keyframe
    assert keyframe_allowed(100.0, 99.9) is False      # inside cooldown
    assert keyframe_allowed(100.0, 100.0 - KEYFRAME_COOLDOWN_S) is True


def test_host_stats_reports_frames_skipped():
    h = _host()
    try:
        assert h.stats_snapshot()["frames_skipped"] == 0
    finally:
        h.stop()


def test_keyframe_requests_honor_cooldown():
    h = _host()
    c = None
    try:
        h.start()
        c = PhoneClient("127.0.0.1", h.address[1], h.code, h.host_id.hex())
        assert c.connect(3.0)
        deadline = time.monotonic() + 3.0
        while h.stats_snapshot()["keyframes_sent"] < 1 and time.monotonic() < deadline:
            time.sleep(0.02)
        keys0 = h.stats_snapshot()["keyframes_sent"]
        assert keys0 >= 1
        t0 = time.monotonic()
        sent = 0
        while time.monotonic() - t0 < 0.5:
            c._request_keyframe()
            time.sleep(0.01)
            sent += 1
        keys1 = h.stats_snapshot()["keyframes_sent"]
        # 0.5 s with a 0.25 s cooldown allows at most a few forced keyframes,
        # not one per request.
        assert sent >= 20
        assert 1 <= keys1 - keys0 <= 3, (keys0, keys1, sent)
    finally:
        if c is not None:
            c.close()
        h.stop()
