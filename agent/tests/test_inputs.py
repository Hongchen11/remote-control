"""Input encoding, decoding and dedupe tests."""
from __future__ import annotations

import pytest

from remotecontrol.inputs import (
    EV_CLOSE,
    EV_KEY,
    EV_KEY_EXT,
    EV_MOUSE_BUTTON,
    EV_MOUSE_MOVE,
    EV_TEXT,
    EV_WHEEL,
    KEY_F13,
    KEY_MEDIA_PLAY_PAUSE,
    KEY_MEDIA_VOLUME_UP,
    KEY_RETURN,
    MOD_CTRL,
    MOUSE_LEFT,
    InputDeduper,
    InputEvent,
    decode_input,
    encode_input,
)


@pytest.mark.parametrize(
    "event",
    [
        InputEvent.mouse_move(0, 65535),
        InputEvent.mouse_move(1234, 5678),
        InputEvent.mouse_button(MOUSE_LEFT, True, 100, 200),
        InputEvent.mouse_button(3, False, 100, 200),
        InputEvent.wheel(0, -3),
        InputEvent.wheel(-1, 5),
        InputEvent.key(KEY_RETURN, True, MOD_CTRL),
        InputEvent.key(0x61, False),
        InputEvent.key(KEY_F13, True),
        InputEvent.key_ext(KEY_MEDIA_PLAY_PAUSE, True),
        InputEvent.key_ext(KEY_MEDIA_VOLUME_UP, False, MOD_CTRL),
        InputEvent.text_event("hello world"),
        InputEvent.close(),
    ],
)
def test_input_roundtrip(event):
    payload = encode_input(42, event)
    seq, decoded = decode_input(payload)
    assert seq == 42
    assert decoded == event


def test_f13_to_f24_use_key_event():
    # F13..F24 fit in the 16-bit keysym of EV_KEY (#139).
    for i in range(12):
        payload = encode_input(1, InputEvent.key(KEY_F13 + i, True))
        seq, decoded = decode_input(payload)
        assert seq == 1
        assert decoded.keysym == KEY_F13 + i
        assert decoded.type == EV_KEY


def test_media_keys_use_key_ext():
    # Media keysyms are above 0xFFFF, so they need EV_KEY_EXT (#139).
    payload = encode_input(2, InputEvent.key_ext(KEY_MEDIA_PLAY_PAUSE, True, MOD_CTRL))
    assert payload[4] == 7
    seq, decoded = decode_input(payload)
    assert seq == 2
    assert decoded.keysym == KEY_MEDIA_PLAY_PAUSE
    assert decoded.pressed is True
    assert decoded.modifiers == MOD_CTRL


@pytest.mark.parametrize(
    "payload",
    [
        b"\x01\x00\x00\x00\x01\x00\x00",  # MOUSE_MOVE needs 4 body bytes
        b"\x01\x00\x00\x00\x02\x00\x00\x00",  # MOUSE_BUTTON needs 6
        b"\x01\x00\x00\x00\x03\x00\x00",  # WHEEL needs 4
        b"\x01\x00\x00\x00\x04\x00\x00",  # KEY needs 4
        b"\x01\x00\x00\x00\x07\x00",  # KEY_EXT needs 6 (#139)
        b"\x01\x00\x00\x00\x05",  # TEXT needs the length byte
    ],
)
def test_short_body_rejected_as_value_error(payload):
    # The host catches ValueError; every short body must raise it, not
    # struct.error or IndexError.
    with pytest.raises(ValueError):
        decode_input(payload)


def test_text_longer_than_declared_length_rejected():
    # Declared length 5, but only 2 bytes of text follow.
    with pytest.raises(ValueError):
        decode_input(b"\x01\x00\x00\x00\x05\x05hi")


def test_text_truncated_to_declared_length():
    seq, decoded = decode_input(b"\x01\x00\x00\x00\x05\x02hiXX")
    assert seq == 1
    assert decoded.text == "hi"


def test_text_truncates_to_64_bytes():
    payload = encode_input(1, InputEvent.text_event("x" * 200))
    seq, decoded = decode_input(payload)
    assert seq == 1
    assert decoded.text == "x" * 64


def test_unknown_type_rejected():
    with pytest.raises(ValueError):
        encode_input(1, InputEvent(type=99))
    with pytest.raises(ValueError):
        decode_input(b"\x01\x00\x00\x00\x63")


def test_short_payload_rejected():
    with pytest.raises(ValueError):
        decode_input(b"\x01")


def test_deduper_in_order_and_duplicates():
    d = InputDeduper()
    assert d.accept(1) is True
    assert d.accept(2) is True
    assert d.accept(2) is False
    assert d.accept(1) is False
    assert d.accept(3) is True


def test_deduper_reorder_within_window():
    d = InputDeduper(window=16)
    assert d.accept(10) is True
    assert d.accept(8) is True   # reordered, still new
    assert d.accept(9) is True
    assert d.accept(8) is False  # duplicate
    assert d.accept(11) is True


def test_deduper_very_old_rejected():
    d = InputDeduper(window=8)
    assert d.accept(100) is True
    assert d.accept(100 - 20) is False
    assert d.accept(101) is True
