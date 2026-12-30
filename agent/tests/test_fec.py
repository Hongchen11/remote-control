"""Phase 2c: video loss repair, repeat last fragment plus one parity fragment (#135)."""
from __future__ import annotations

import os

from remotecontrol.crypto import DIR_C2H, derive_master_key, new_host_id
from remotecontrol.protocol import (
    CAP_FEC,
    T_VIDEO,
    T_VIDEO_FEC,
    FrameReassembler,
    SecureChannel,
    fragment_frame,
    max_chunk_size,
)


def _channels():
    master = derive_master_key("123456", new_host_id())
    return (
        SecureChannel(master, 0x11223344, DIR_C2H),
        SecureChannel(master, 0x11223344, DIR_C2H),
    )


def _feed(reasm, rx, datagrams, skip=()):
    done = None
    for i, d in enumerate(datagrams):
        if i in skip:
            continue
        pkt, payload = rx.open(d)
        done = reasm.add(pkt, payload) or done
    return done


def test_no_fec_keeps_the_old_packet_count():
    tx, rx = _channels()
    data = os.urandom(10_000)
    datagrams = fragment_frame(tx, 1, data, 1, 2, 640, 360, True)
    assert len(datagrams) == -(-len(data) // max_chunk_size(1200))
    pkt, _ = rx.open(datagrams[0])
    assert pkt.type == T_VIDEO


def test_fec_adds_repeat_and_parity():
    tx, rx = _channels()
    data = os.urandom(10_000)
    plain = fragment_frame(tx, 2, data, 1, 2, 640, 360, False)
    fec = fragment_frame(tx, 2, data, 1, 2, 640, 360, False, fec=True)
    assert len(fec) == len(plain) + 2
    pkts = [rx.open(d)[0] for d in fec]
    assert all(p.type == T_VIDEO for p in pkts[:-1])
    assert pkts[-1].type == T_VIDEO_FEC
    # The repeat is the last video fragment again, with a new seq.
    n = len(plain)
    assert pkts[n - 1].frag_index == pkts[n].frag_index == n - 1
    assert pkts[n - 1].seq != pkts[n].seq
    # A one-fragment frame needs no repair datagrams.
    small = fragment_frame(tx, 3, b"x" * 100, 1, 2, 640, 360, False, fec=True)
    assert len(small) == 1


def test_parity_recovers_one_lost_fragment():
    for lost in (0, 3, -3):  # first, a middle one, and the last fragment
        tx, rx = _channels()
        data = os.urandom(10_000)
        datagrams = fragment_frame(tx, 10, data, 11, 22, 1280, 720, True, fec=True)
        video_count = len(datagrams) - 2  # two repair datagrams follow the video ones
        index = lost if lost >= 0 else video_count + lost
        reasm = FrameReassembler()
        done = _feed(reasm, rx, datagrams, skip={index})
        assert done is not None, f"fragment {index} was not recovered"
        assert done.data == data
        assert done.frame_id == 10 and done.keyframe is True
        assert reasm.recovered == 1


def test_without_parity_a_lost_fragment_is_still_lost():
    tx, rx = _channels()
    data = os.urandom(10_000)
    datagrams = fragment_frame(tx, 11, data, 11, 22, 1280, 720, False, fec=True)
    reasm = FrameReassembler()
    # Drop one data fragment and the parity datagram (the last one).
    done = _feed(reasm, rx, datagrams, skip={2, len(datagrams) - 1})
    assert done is None
    assert reasm.recovered == 0


def test_two_lost_fragments_are_not_recovered():
    tx, rx = _channels()
    data = os.urandom(10_000)
    datagrams = fragment_frame(tx, 12, data, 11, 22, 1280, 720, False, fec=True)
    reasm = FrameReassembler()
    done = _feed(reasm, rx, datagrams, skip={1, 4})
    assert done is None
    assert reasm.recovered == 0
