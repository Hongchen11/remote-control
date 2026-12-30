"""Capture, encoder and decoder tests."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np

from remotecontrol.capture import SyntheticCapture, create_capture
from remotecontrol.encoder import H264Decoder, H264Encoder, contains_idr


def test_synthetic_capture_frames_change_and_match_shape():
    cap = SyntheticCapture(320, 180)
    a = cap.grab()
    b = cap.grab()
    assert a.shape == (180, 320, 3) and a.dtype == np.uint8
    assert not np.array_equal(a, b)


def test_create_capture_synthetic():
    cap = create_capture("synthetic", 160, 90)
    assert (cap.width, cap.height) == (160, 90)
    assert cap.grab().shape == (90, 160, 3)


def test_encoder_decoder_roundtrip_and_low_latency_shape():
    cap = SyntheticCapture(640, 360)
    enc = H264Encoder(640, 360, fps=60, bitrate=2_000_000)
    dec = H264Decoder()

    first_packets = enc.encode(cap.grab())
    assert len(first_packets) == 1
    assert contains_idr(first_packets[0]) is True

    images = dec.decode(first_packets[0])
    assert len(images) == 1 and images[0].shape == (360, 640, 3)

    # Next frames are P-frames, not keyframes.
    for _ in range(5):
        packets = enc.encode(cap.grab())
        assert len(packets) == 1
        assert contains_idr(packets[0]) is False
        images = dec.decode(packets[0])
        assert len(images) == 1

    # Quality check on a later frame: mean absolute error must be small.
    ref = cap.grab()
    packets = enc.encode(ref)
    out = dec.decode(packets[0])[-1]
    mae = float(np.mean(np.abs(out.astype(np.int16) - ref.astype(np.int16))))
    assert mae < 30.0, f"decoded frame differs too much (MAE {mae:.1f})"
    enc.close()
    dec.close()


def test_force_keyframe():
    cap = SyntheticCapture(320, 180)
    enc = H264Encoder(320, 180, fps=30, bitrate=1_000_000)
    assert contains_idr(enc.encode(cap.grab())[0]) is True
    assert contains_idr(enc.encode(cap.grab())[0]) is False
    enc.force_keyframe()
    assert contains_idr(enc.encode(cap.grab())[0]) is True
    enc.close()


def test_measure_encoder_libx264():
    from remotecontrol.encoder import H264Encoder
    ms = H264Encoder.measure("libx264", 160, 90, fps=30, bitrate=500_000, frames=2)
    assert ms > 0


def test_probe_encoders_keeps_order_and_errors(monkeypatch):
    from remotecontrol import encoder as enc_mod

    def fake_measure(cls, name, width, height, fps=30, bitrate=4_000_000, frames=6):
        if name == "libx264":
            return 4.5
        raise RuntimeError(f"no device for {name}")

    monkeypatch.setattr(enc_mod.H264Encoder, "measure", classmethod(fake_measure))
    results = enc_mod.probe_encoders(160, 90, 30, 500_000, 2)
    assert [r["name"] for r in results] == list(enc_mod.PROBE_ORDER)
    ok = [r for r in results if r["ok"]]
    assert ok == [{"name": "libx264", "ok": True, "ms": 4.5, "error": None}]
    bad = [r for r in results if not r["ok"]]
    assert len(bad) == len(enc_mod.PROBE_ORDER) - 1
    text = enc_mod.format_probe(results)
    assert "libx264" in text and "ok   4.50 ms/frame" in text
    assert "h264_nvenc" in text and "no   no device for h264_nvenc" in text


def test_probe_encoders_flag_is_in_the_host_parser():
    from remotecontrol.__main__ import build_parser
    args = build_parser().parse_args(["host", "--probe-encoders", "--width", "160", "--height", "90"])
    assert args.probe_encoders is True
    assert args.func.__name__ == "cmd_host"


def test_idr_detection_small_start_code():
    # 3-byte start code followed by NAL type 5 (IDR slice).
    assert contains_idr(b"\x00\x00\x01\x65" + b"junk") is True
    assert contains_idr(b"\x00\x00\x00\x01\x41" + b"junk") is False
    assert contains_idr(b"") is False


_NO_CV2_PRELUDE = (
    "import sys\n"
    "class Block:\n"
    "    def find_spec(self, name, path=None, target=None):\n"
    "        if name == 'cv2':\n"
    "            raise ModuleNotFoundError(\"No module named 'cv2'\")\n"
    "        return None\n"
    "sys.meta_path.insert(0, Block())\n"
)


def _run_without_cv2(body: str) -> None:
    # Linux CI does not install OpenCV. Simulate that in a fresh process, so
    # the import and the encode path cannot depend on cv2 being present.
    code = (
        _NO_CV2_PRELUDE
        + "import numpy as np\n"
        + "from remotecontrol.encoder import H264Decoder, H264Encoder\n"
        + "assert 'cv2' not in sys.modules\n"
        + body
    )
    agent_dir = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(agent_dir),
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_encoder_imports_without_cv2():
    _run_without_cv2(
        "enc = H264Encoder.__new__(H264Encoder)\n"
        "enc.width, enc.height, enc.name = 4, 4, 'libx264'\n"
        "frame = np.zeros((4, 4, 3), dtype=np.uint8)\n"
        "assert enc.prepare(frame) is frame\n"
    )


def test_encoder_roundtrip_without_cv2():
    # No cv2: prepare() returns BGR, and libav (swscale) converts it slowly.
    # The slower path must still encode and decode correctly.
    _run_without_cv2(
        "w, h = 320, 180\n"
        "frame = np.zeros((h, w, 3), dtype=np.uint8)\n"
        "frame[:, :, 0] = np.linspace(0, 255, w, dtype=np.uint8)[None, :]\n"
        "frame[:, :, 1] = np.linspace(0, 255, h, dtype=np.uint8)[:, None]\n"
        "frame[:, :, 2] = 60\n"
        "enc = H264Encoder(w, h, fps=30, bitrate=1_000_000, encoder='libx264')\n"
        "dec = H264Decoder()\n"
        "assert enc.prepare(frame) is frame\n"
        "packets = enc.encode(frame)\n"
        "assert len(packets) == 1\n"
        "images = dec.decode(packets[0])\n"
        "assert len(images) == 1 and images[0].shape == (h, w, 3)\n"
        "mae = float(np.mean(np.abs(images[0].astype(np.int16) - frame.astype(np.int16))))\n"
        "assert mae < 20.0, f'decoded frame differs too much (MAE {mae:.1f})'\n"
        "for _ in range(3):\n"
        "    packets = enc.encode(frame)\n"
        "    assert len(packets) == 1\n"
        "    assert len(dec.decode(packets[0])) == 1\n"
        "enc.close()\n"
        "dec.close()\n"
    )

def test_decoder_skips_p_frames_after_loss_until_keyframe():
    # After a lost frame, a P-frame has no reference frames. The decoder must
    # not give it to PyAV (that can crash libav); it waits for an IDR.
    cap = SyntheticCapture(320, 180)
    enc = H264Encoder(320, 180, fps=30, bitrate=1_000_000)
    dec = H264Decoder()
    calls = []
    real_codec = dec.codec

    class Spy:
        def decode(self, packet):
            calls.append(1)
            return real_codec.decode(packet)

    dec.codec = Spy()
    try:
        key = enc.encode(cap.grab())[0]
        p1 = enc.encode(cap.grab())[0]
        p2 = enc.encode(cap.grab())[0]
        p3 = enc.encode(cap.grab())[0]
        assert contains_idr(key) and not contains_idr(p1)
        assert len(dec.decode(key)) == 1
        assert len(dec.decode(p1)) == 1
        before = len(calls)

        dec.mark_loss()
        assert dec.decode(p2) == []
        assert dec.decode(p3) == []
        assert len(calls) == before, "P-frames must not reach the codec after a loss"

        enc.force_keyframe()
        key2 = enc.encode(cap.grab())[0]
        assert contains_idr(key2)
        assert len(dec.decode(key2)) == 1
        p4 = enc.encode(cap.grab())[0]
        assert len(dec.decode(p4)) == 1
        assert len(calls) == before + 2
    finally:
        enc.close()
        dec.close()
