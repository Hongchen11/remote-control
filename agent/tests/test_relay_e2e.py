"""Relay path end to end: host and client through a relay, bad room and bad key."""
from __future__ import annotations

import socket
import threading
import time

from remotecontrol.__main__ import build_parser
from remotecontrol.client import PhoneClient
from remotecontrol.host import Host, HostConfig
from remotecontrol.injector import RecordingInjector
from remotecontrol.inputs import KEY_RETURN, InputEvent
from remotecontrol.relay import RelayServer

from .helpers import wait_until


def _host(relay_addr, room):
    host = Host(
        HostConfig(
            port=0, width=320, height=180, fps=30, bitrate=2_000_000,
            capture="synthetic", injector="recording", verbose=False,
            relay_addr=relay_addr, relay_room=room,
        )
    )
    host.injector = RecordingInjector()
    return host


def _blackhole():
    """A UDP socket that takes datagrams and never answers (a blocked NAT)."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", 0))
    sock.settimeout(0.05)
    stop = threading.Event()

    def drain():
        while not stop.is_set():
            try:
                sock.recvfrom(65535)
            except socket.timeout:
                continue
            except OSError:
                break

    thread = threading.Thread(target=drain, daemon=True)
    thread.start()

    def close():
        stop.set()
        thread.join(timeout=1.0)
        sock.close()

    return sock.getsockname()[1], close


def test_relay_path_host_and_client_end_to_end():
    relay = RelayServer(bind="127.0.0.1", port=0)
    relay.start()
    relay_addr = ("127.0.0.1", relay.address[1])
    h = _host(relay_addr, "ROOM-E2E")
    hole_port, close_hole = _blackhole()
    c = None
    try:
        h.start()
        assert wait_until(lambda: "ROOM-E2E" in relay.rooms, 2.0)
        # The direct target is blocked, so session data goes through the relay.
        c = PhoneClient(
            "127.0.0.1", hole_port, h.code, h.host_id.hex(),
            relay_addr=relay_addr, room="ROOM-E2E", direct_timeout_s=0.3,
        )
        assert c.connect(3.0) is True
        assert c.path == "relay"
        assert c.connected
        assert h.stats_snapshot()["path"] == "relay"

        c.send_input(InputEvent.key(KEY_RETURN, True))
        stats = c.run(duration_s=0.6, send_inputs=False)
        assert stats.frames_received >= 8
        assert stats.keyframes_received >= 1
        assert wait_until(lambda: len(h.injector.events) >= 1, 1.0)
        assert h.injector.events[-1].keysym == KEY_RETURN
        assert relay.forwarded > 0
    finally:
        if c is not None:
            c.close()
        close_hole()
        h.stop()
        relay.stop()


def test_relay_wrong_room_or_missing_key_is_rejected():
    relay = RelayServer(bind="127.0.0.1", port=0)
    relay.start()
    relay_addr = ("127.0.0.1", relay.address[1])
    h = _host(relay_addr, "ROOM-KEY")
    raw = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    raw.bind(("127.0.0.1", 0))
    raw.settimeout(1.0)
    c = None
    try:
        h.start()
        assert wait_until(lambda: "ROOM-KEY" in relay.rooms, 2.0)

        # A join without the pairing key gets the same error as a missing room.
        raw.sendto(b'{"t":"join","room":"ROOM-KEY"}', relay_addr)
        data, _ = raw.recvfrom(65535)
        assert b'"error"' in data and b"no such room" in data
        raw.sendto(b'{"t":"join","room":"NO-SUCH-ROOM","auth":"deadbeef"}', relay_addr)
        data, _ = raw.recvfrom(65535)
        assert b'"error"' in data
        assert not relay.rooms["ROOM-KEY"].client_addr

        # A client with the wrong room cannot join the host's room.
        c = PhoneClient(
            None, None, h.code, h.host_id.hex(),
            relay_addr=relay_addr, room="WRONG-ROOM", direct_timeout_s=0.2,
        )
        assert c.connect(0.8) is False
        assert not c.connected
        c.close()
        c = None

        # A client with a wrong pairing code fails the room proof and cannot connect.
        c = PhoneClient(
            None, None, "wrong-code", h.host_id.hex(),
            relay_addr=relay_addr, room="ROOM-KEY", direct_timeout_s=0.2,
        )
        assert c.connect(0.8) is False
        assert not c.connected
        assert relay.forwarded == 0
    finally:
        raw.close()
        if c is not None:
            c.close()
        h.stop()
        relay.stop()


def test_relay_flags_parse_for_host():
    args = build_parser().parse_args(
        ["host", "--relay", "127.0.0.1:47801", "--room", "ROOM42"]
    )
    assert args.relay == "127.0.0.1:47801"
    assert args.room == "ROOM42"
