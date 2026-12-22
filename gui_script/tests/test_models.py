"""Tests for models.py. Run from gui_script/:  python -m pytest"""

import numpy as np
import pytest

from ra0l1_viewer.models import (
    AccelBuffer,
    AccelFeed,
    Hold,
    LinkStats,
    MotionTracker,
    Point,
    blocks_advanced,
    connect_mask,
)
from ra0l1_viewer.protocol import COMPANY_ID, V1_PLACEHOLDER, encode_v1, parse_advert


# --- AccelBuffer -----------------------------------------------------------

def fill(buf: AccelBuffer, n: int) -> None:
    """t = 0..n-1; Z clipped on every 3rd point; gap before every 4th."""
    for i in range(n):
        buf.append(float(i), i * 0.1, -i * 0.1, 1.0,
                   clipped=(False, False, i % 3 == 0), gap_before=(i % 4 == 0))


def test_empty_buffer():
    buf = AccelBuffer(8)
    v = buf.view()
    assert len(buf) == 0
    assert v.t.shape == (0,) and v.xyz.shape == (0, 3)
    assert v.clipped.shape == (0, 3) and v.gap_before.shape == (0,)
    assert buf.latest() is None


def test_partial_fill_in_order():
    buf = AccelBuffer(8)
    fill(buf, 3)
    v = buf.view()
    assert len(buf) == 3
    np.testing.assert_array_equal(v.t, [0.0, 1.0, 2.0])
    np.testing.assert_allclose(v.xyz[:, 0], [0.0, 0.1, 0.2])
    np.testing.assert_array_equal(v.clipped[:, 2], [True, False, False])
    assert not v.clipped[:, :2].any()  # X and Y never clipped
    np.testing.assert_array_equal(v.gap_before, [True, False, False])


def test_default_flags():
    buf = AccelBuffer(4)
    buf.append(0.0, 0.0, 0.0, 1.0)
    v = buf.view()
    assert not v.clipped.any() and not v.gap_before.any()


def test_wraparound_keeps_newest_in_order():
    buf = AccelBuffer(4)
    fill(buf, 6)  # t = 0..5, capacity 4 -> keeps 2..5
    v = buf.view()
    assert len(buf) == 4
    np.testing.assert_array_equal(v.t, [2.0, 3.0, 4.0, 5.0])
    np.testing.assert_allclose(v.xyz[:, 1], [-0.2, -0.3, -0.4, -0.5])
    np.testing.assert_array_equal(v.clipped[:, 2], [False, True, False, False])
    np.testing.assert_array_equal(v.gap_before, [False, False, True, False])


def test_latest():
    buf = AccelBuffer(4)
    fill(buf, 7)  # newest is t=6: Z clipped (6 % 3 == 0)
    p = buf.latest()
    assert isinstance(p, Point)
    assert (p.t, p.x, p.y, p.z) == pytest.approx((6.0, 0.6, -0.6, 1.0))
    assert p.clipped == (False, False, True)


def test_view_filters_by_time():
    buf = AccelBuffer(4)
    fill(buf, 6)
    v = buf.view(t_min=3.5)
    np.testing.assert_array_equal(v.t, [4.0, 5.0])
    assert v.xyz.shape == (2, 3) and v.clipped.shape == (2, 3) and v.gap_before.shape == (2,)


def test_view_returns_copies():
    buf = AccelBuffer(4)
    fill(buf, 2)
    v = buf.view()
    v.t[0] = 99.0
    v.clipped[:] = True
    assert buf.view().t[0] == 0.0
    assert not buf.view().clipped[1].any()


def test_clear():
    buf = AccelBuffer(4)
    fill(buf, 5)
    buf.clear()
    assert len(buf) == 0
    assert buf.view().t.size == 0


def test_capacity_must_be_positive():
    with pytest.raises(ValueError):
        AccelBuffer(0)


# --- connect_mask ----------------------------------------------------------

def test_connect_mask_no_gaps():
    np.testing.assert_array_equal(connect_mask(np.zeros(4, dtype=bool)), [1, 1, 1, 1])


def test_connect_mask_breaks_before_flagged_point():
    gap = np.array([False, False, True, False])
    # point 2 starts a new segment: don't join 1 -> 2
    np.testing.assert_array_equal(connect_mask(gap), [1, 0, 1, 1])


def test_connect_mask_first_point_flag_is_irrelevant():
    np.testing.assert_array_equal(connect_mask(np.array([True, False])), [1, 1])


def test_connect_mask_short_inputs():
    assert connect_mask(np.zeros(0, dtype=bool)).shape == (0,)
    np.testing.assert_array_equal(connect_mask(np.array([True])), [1])


# --- LinkStats -------------------------------------------------------------

def test_no_packets_is_scanning():
    s = LinkStats()
    assert s.state(now=10.0) == LinkStats.SCANNING
    assert s.age(10.0) is None
    assert s.rate(10.0) == 0.0


def test_receiving_then_no_signal_after_timeout():
    s = LinkStats(timeout=3.0)
    s.record(t=1.0, rssi=-50, version=0)
    assert s.state(now=3.9) == LinkStats.RECEIVING
    assert s.state(now=4.0) == LinkStats.RECEIVING  # exactly 3 s: still receiving
    assert s.state(now=4.1) == LinkStats.NO_SIGNAL
    assert s.age(now=4.1) == pytest.approx(3.1)


def test_default_timeout_is_5_s():
    # 3 s gave false "no signal" with the board still (Windows misses most adverts).
    s = LinkStats()
    s.record(t=0.0, rssi=-50, version=0)
    assert s.state(now=4.9) == LinkStats.RECEIVING
    assert s.state(now=5.1) == LinkStats.NO_SIGNAL


def test_rate_over_window():
    s = LinkStats(rate_window=5.0)
    for t in np.arange(0.0, 10.0, 0.5):  # 2 packets/s for 10 s
        s.record(t=float(t), rssi=-50, version=0)
    # packets at 5.0..9.5 are inside [5.0, 10.0] -> 10 packets / 5 s
    assert s.rate(now=10.0) == pytest.approx(2.0)
    # 20 s later the window is empty
    assert s.rate(now=30.0) == 0.0


def test_last_values_and_total():
    s = LinkStats()
    s.record(t=1.0, rssi=-60, version=0)
    s.record(t=2.0, rssi=-45, version=None)  # e.g. unknown payload
    assert s.last_rssi == -45
    assert s.last_version == 0  # unknown payload keeps the last known version
    assert s.total == 2


def test_reset():
    s = LinkStats(rate_window=2.0, timeout=1.0)
    s.record(t=1.0, rssi=-60, version=0)
    s.reset()
    assert s.total == 0 and s.last_time is None
    assert s.rate_window == 2.0 and s.timeout == 1.0


# --- MotionTracker ---------------------------------------------------------

def adv(raw_hex: str, t: float):
    a = parse_advert("RA0L1", {COMPANY_ID: bytes.fromhex(raw_hex)}, -50, t)
    assert a is not None
    return a


SAMPLE_A = "00 00 00 00 00 40"
SAMPLE_B = "01 00 00 00 00 40"


def test_motion_unknown_until_two_samples():
    m = MotionTracker()
    assert m.state == MotionTracker.UNKNOWN
    m.update(adv(SAMPLE_A, 0.0))
    assert m.state == MotionTracker.UNKNOWN  # nothing to compare yet


def test_motion_first_repeat_is_still():
    m = MotionTracker()
    m.update(adv(SAMPLE_A, 0.0))
    m.update(adv(SAMPLE_A, 0.8))  # no change seen at all: board resting
    assert m.state == MotionTracker.STILL


def test_motion_change_is_moving():
    m = MotionTracker()
    m.update(adv(SAMPLE_A, 0.0))
    m.update(adv(SAMPLE_B, 0.8))
    assert m.state == MotionTracker.MOVING


def test_motion_repeat_soon_after_change_stays_moving():
    # The MCU stays awake ~2 s after motion (LED fade), and quick repeats happen
    # while moving when two adverts are heard within one ~100 ms payload update.
    m = MotionTracker(still_after_s=2.0)
    m.update(adv(SAMPLE_A, 0.0))
    m.update(adv(SAMPLE_B, 1.0))
    m.update(adv(SAMPLE_B, 1.1))
    m.update(adv(SAMPLE_B, 2.9))
    assert m.state == MotionTracker.MOVING


def test_motion_repeat_after_still_time_is_still():
    m = MotionTracker(still_after_s=2.0)
    m.update(adv(SAMPLE_A, 0.0))
    m.update(adv(SAMPLE_B, 1.0))
    m.update(adv(SAMPLE_B, 3.0))
    assert m.state == MotionTracker.STILL


def test_motion_silence_alone_is_not_still():
    # No adverts heard for a while: no evidence, so the state doesn't change.
    m = MotionTracker()
    m.update(adv(SAMPLE_A, 0.0))
    m.update(adv(SAMPLE_B, 1.0))
    assert m.state == MotionTracker.MOVING  # stays until a repeat is actually heard


def test_motion_placeholder_is_still():
    m = MotionTracker()
    m.update(adv("ff ff ff ff ff ff", 0.0))
    assert m.state == MotionTracker.STILL
    m.update(adv(SAMPLE_A, 1.0))  # first IMU sample after boot = motion
    assert m.state == MotionTracker.MOVING


def test_motion_reset_to_placeholder_is_still():
    m = MotionTracker()
    m.update(adv(SAMPLE_A, 0.0))
    m.update(adv(SAMPLE_B, 0.5))
    m.update(adv("ff ff ff ff ff ff", 0.9))  # board restarted
    assert m.state == MotionTracker.STILL


def test_motion_default_still_wait_is_1_s():
    m = MotionTracker()
    m.update(adv(SAMPLE_A, 0.0))
    m.update(adv(SAMPLE_B, 1.0))
    m.update(adv(SAMPLE_B, 1.9))
    assert m.state == MotionTracker.MOVING
    m.update(adv(SAMPLE_B, 2.1))
    assert m.state == MotionTracker.STILL


# Real adverts from the shake test on 2026-12-18, with the end-of-motion
# firmware fix (resting orientation advertised when the LED fade ends):
# (arrival time s, raw payload, state expected with the 1 s rule).
SHAKE_TEST = [
    (0.67, "60 02 4a ff 6a 3b", "unknown"),
    (0.79, "12 0a e2 f8 54 4b", "moving"),
    (0.91, "8c f9 0c 00 58 35", "moving"),
    (1.97, "b2 00 92 01 e4 48", "moving"),
    (4.10, "bc 00 fa ff f8 40", "moving"),  # resting advert after rest 1
    (4.92, "bc 00 fa ff f8 40", "moving"),
    (5.74, "bc 00 fa ff f8 40", "still"),
    (6.35, "bc 00 fa ff f8 40", "still"),
    (7.17, "bc 00 fa ff f8 40", "still"),
    (8.81, "58 05 f6 fb a6 3f", "moving"),
    (8.95, "18 01 ae f9 50 3d", "moving"),
    (9.30, "fa 05 d4 fc 8e 3e", "moving"),
    (10.60, "b0 fc 22 04 fc 38", "moving"),
    (11.67, "de f6 38 fe cc 41", "moving"),
    (12.83, "a2 fd e6 ff e4 40", "moving"),
    (15.21, "b8 00 ea ff fe 40", "moving"),  # resting advert after rest 2
    (16.85, "b8 00 ea ff fe 40", "still"),  # the only repeat heard in rest 2
    (21.23, "b0 01 aa fa 4e 47", "moving"),
    (22.16, "f8 fa 08 fd 3e 3c", "moving"),
    (24.65, "88 00 b6 02 64 41", "moving"),
    (25.47, "88 00 b6 02 64 41", "moving"),
    (25.96, "ca 00 f6 ff ec 40", "moving"),  # resting advert after rest 3
    (26.78, "ca 00 f6 ff ec 40", "moving"),
    (27.40, "ca 00 f6 ff ec 40", "still"),
    (27.60, "ca 00 f6 ff ec 40", "still"),
    (28.42, "ca 00 f6 ff ec 40", "still"),
    (30.67, "ca 00 f6 ff ec 40", "still"),
    (31.28, "ca 00 f6 ff ec 40", "still"),
    (33.17, "9e fd c0 ff 5c 34", "moving"),
    (33.27, "90 f8 64 ff b6 4e", "moving"),
    (33.75, "00 f5 8e fe 9c 41", "moving"),
    (34.21, "04 f3 2e ff 48 46", "moving"),
]


def test_motion_replay_shake_test():
    m = MotionTracker()
    for t, raw, expected in SHAKE_TEST:
        m.update(adv(raw, t))
        assert m.state == expected, f"at {t} s"


def test_motion_2_s_wait_missed_rest_2():
    # Why the wait is 1 s: with 2 s, rest 2 (15.2-21.2 s) never showed still.
    m = MotionTracker(still_after_s=2.0)
    states = {}
    for t, raw, _ in SHAKE_TEST:
        m.update(adv(raw, t))
        states[t] = m.state
    assert states[16.85] == MotionTracker.MOVING


def test_motion_unknown_payload_ignored():
    m = MotionTracker()
    m.update(adv(SAMPLE_A, 0.0))
    m.update(adv(SAMPLE_B, 0.5))
    m.update(adv("01 02 05", 9.0))
    assert m.state == MotionTracker.MOVING


# --- MotionTracker, v1 (from the motion byte) ------------------------------

def moving(seq: int, t: float, z: int = 16384):
    """A v1 moving block; its two samples differ slightly."""
    return adv(encode_v1(seq, 1, (0, 0, z), (100, 0, z)).hex(), t)


def still(seq: int, t: float, z: int = 16384):
    return adv(encode_v1(seq, 0, (0, 0, z)).hex(), t)


def placeholder(t: float):
    return adv(V1_PLACEHOLDER.hex(), t)


def test_motion_v1_follows_the_motion_byte():
    m = MotionTracker()
    m.update(placeholder(0.0))
    assert m.state == MotionTracker.STILL
    m.update(moving(1, 1.0))
    assert m.state == MotionTracker.MOVING
    m.update(moving(1, 2.9))  # LED fade: the last moving block repeats
    assert m.state == MotionTracker.MOVING
    m.update(still(2, 3.0))  # no 1 s wait, unlike v0
    assert m.state == MotionTracker.STILL
    m.update(still(3, 4.0))  # small bump: new still block, the payload changed
    assert m.state == MotionTracker.STILL


def test_motion_v1_known_from_the_first_advert():
    m = MotionTracker()
    m.update(moving(7, 0.0))
    assert m.state == MotionTracker.MOVING


def test_motion_v1_ignores_reserved_bits():
    m = MotionTracker()
    m.update(adv(encode_v1(5, 0xFE, (0, 0, 16384)).hex(), 0.0))
    assert m.state == MotionTracker.STILL
    m.update(adv(encode_v1(6, 0xFF, (0, 0, 16384)).hex(), 1.0))
    assert m.state == MotionTracker.MOVING


# --- blocks_advanced -------------------------------------------------------

@pytest.mark.parametrize(
    "prev, seq, silence, expected",
    [
        (10, 11, 0.04, 1),
        (254, 1, 0.12, 3),  # across the wrap
        (58, 62, 2.7, 4),  # fewer than the time allows: the board was mostly still
        (7, 7, 10.2, 256),  # same seq, different block: a full turn
        (7, 7, 1.0, None),  # the same, but too soon for a full turn: restarted
        (200, 3, 1.0, None),  # 59 blocks in 1 s is impossible: restarted
        (10, 14, 10.24, None),  # may have gone round more than once
    ],
)
def test_blocks_advanced(prev, seq, silence, expected):
    assert blocks_advanced(prev, seq, silence) == expected


# --- AccelFeed -------------------------------------------------------------

def feed_of(*adverts) -> AccelFeed:
    feed = AccelFeed(AccelBuffer(64), timeout=5.0)
    for a in adverts:
        feed.update(a)
    return feed


def times(feed: AccelFeed) -> list[float]:
    return feed.buffer.view().t.tolist()


def gaps(feed: AccelFeed) -> list[bool]:
    return feed.buffer.view().gap_before.tolist()


def test_feed_moving_block_adds_two_points_20_ms_apart():
    feed = feed_of(moving(1, 10.0))
    assert times(feed) == pytest.approx([9.98, 10.0])


def test_feed_still_block_adds_one_point():
    feed = feed_of(still(1, 10.0))
    assert times(feed) == [10.0]


def test_feed_repeated_block_adds_nothing():
    feed = feed_of()
    assert feed.update(moving(1, 10.0)) is True
    assert feed.update(moving(1, 10.2)) is False
    assert feed.update(still(2, 12.0)) is True
    assert feed.update(still(2, 12.2)) is False
    assert feed.update(still(2, 13.0)) is False
    assert times(feed) == pytest.approx([9.98, 10.0, 12.0])
    assert feed.blocks_heard == 2


def test_feed_same_seq_with_other_samples_is_a_new_block():
    feed = feed_of(moving(9, 0.0, z=16000), moving(9, 10.24, z=17000))
    assert len(feed.buffer) == 4
    assert feed.blocks_heard == 2


def test_feed_v0_repeats_still_add_points():
    feed = feed_of(adv(SAMPLE_A, 1.0), adv(SAMPLE_A, 1.8), adv(SAMPLE_A, 2.6))
    assert times(feed) == [1.0, 1.8, 2.6]
    assert feed.holds(2.7) == []
    assert (feed.blocks_heard, feed.blocks_sent) == (0, 0)


def test_feed_counts_missed_blocks():
    feed = feed_of(placeholder(0.0), moving(4, 0.12), moving(7, 0.47), moving(7, 1.3), still(8, 2.47))
    assert (feed.blocks_heard, feed.blocks_sent) == (3, 8)


def test_feed_restart_or_long_silence_is_not_counted_as_missed():
    feed = feed_of(moving(200, 0.0), moving(3, 1.0))
    assert (feed.blocks_heard, feed.blocks_sent) == (2, 2)
    feed = feed_of(moving(10, 0.0), moving(90, 30.0))
    assert (feed.blocks_heard, feed.blocks_sent) == (2, 2)


def test_feed_times_strictly_increase():
    # Blocks that arrive at almost the same time would overlap by 20 ms.
    feed = feed_of(moving(1, 1.0), moving(2, 1.005), moving(3, 1.005), still(4, 1.006), moving(5, 1.2))
    t = np.array(times(feed))
    assert len(t) == 9
    assert (np.diff(t) > 0).all()
    assert t[-2:] == pytest.approx([1.18, 1.2])  # caught up with arrival time again


def test_feed_seq_jump_does_not_break_the_line():
    feed = feed_of(moving(1, 0.0), moving(120, 4.8))
    assert gaps(feed) == [False] * 4


def test_feed_long_silence_breaks_the_line():
    feed = feed_of(moving(1, 0.0), moving(2, 5.0), moving(3, 10.1))  # exactly 5 s is still fine
    assert gaps(feed) == [False, False, False, False, True, False]
    feed = feed_of(adv(SAMPLE_A, 0.0), adv(SAMPLE_B, 5.0), adv(SAMPLE_A, 10.1))
    assert gaps(feed) == [False, False, True]


def test_feed_repeats_keep_the_line_together():
    # Silence is measured between adverts, not between points.
    feed = feed_of(moving(1, 0.0), moving(1, 3.0), moving(1, 6.0), moving(2, 7.0))
    assert gaps(feed) == [False] * 4


def test_feed_placeholder_breaks_the_line():
    feed = feed_of(moving(30, 0.0), placeholder(1.0), moving(1, 2.0))
    assert gaps(feed) == [False, False, True, False]
    feed = feed_of(adv(SAMPLE_A, 0.0), adv("ff ff ff ff ff ff", 1.0), adv(SAMPLE_B, 2.0))
    assert gaps(feed) == [False, True]


def test_feed_unknown_payload_adds_nothing():
    feed = feed_of(moving(1, 0.0), adv("02 01 05", 1.0))
    assert len(feed.buffer) == 2


# --- AccelFeed: holds while still ------------------------------------------

G1 = (0.0, 0.0, 1.0)


def test_hold_follows_now_while_adverts_arrive():
    feed = feed_of(still(1, 10.0))
    assert feed.holds(10.0) == []  # nothing to draw yet
    assert feed.holds(12.0) == [Hold(10.0, 12.0, G1)]
    feed.update(still(1, 14.0))
    assert feed.holds(18.0) == [Hold(10.0, 18.0, G1)]


def test_hold_goes_back_to_last_advert_when_signal_is_lost():
    feed = feed_of(still(1, 10.0), still(1, 14.0))
    assert feed.holds(19.0) == [Hold(10.0, 19.0, G1)]
    assert feed.holds(19.1) == [Hold(10.0, 14.0, G1)]


def test_no_hold_while_moving():
    feed = feed_of(moving(1, 10.0), moving(1, 11.0))
    assert feed.holds(12.0) == []


def test_hold_stays_in_history_when_motion_resumes():
    feed = feed_of(still(1, 10.0), still(1, 14.0), moving(3, 15.0))
    (hold,) = feed.holds(16.0)
    assert hold.t0 == 10.0
    assert hold.t1 == pytest.approx(14.98)  # up to the first new point
    assert gaps(feed) == [False, True, False]  # no sloping line across the rest


def test_small_bump_starts_a_new_hold():
    # Too few interrupts for a moving block: still -> new still block.
    feed = feed_of(still(1, 10.0), still(2, 13.0, z=8192))
    assert feed.holds(15.0) == [Hold(10.0, 13.0, G1), Hold(13.0, 15.0, (0.0, 0.0, 0.5))]


def test_hold_ends_at_last_advert_if_the_board_restarts_or_was_out_of_range():
    feed = feed_of(still(1, 10.0), still(1, 12.0), placeholder(13.0))
    assert feed.holds(14.0) == [Hold(10.0, 12.0, G1)]
    feed = feed_of(still(1, 10.0), still(1, 12.0), moving(9, 20.0))
    assert feed.holds(21.0) == [Hold(10.0, 12.0, G1)]
    assert gaps(feed) == [False, True, False]


def test_hold_uses_the_newer_sample_of_a_two_sample_still_block():
    # Later firmware may send motion = 0 with two real samples.
    feed = feed_of(adv(encode_v1(1, 0, (0, 0, 8192), (0, 0, 16384)).hex(), 10.0))
    assert len(feed.buffer) == 2
    assert feed.holds(11.0) == [Hold(10.0, 11.0, G1)]


# The shake recorded from the board on 2026-12-21: (arrival s, seq, moving).
V1_SHAKE = [(1.385, 104, 0), (2.207, 104, 0), (6.106, 104, 0), (10.830, 104, 0), (15.563, 104, 0),
            (17.205, 104, 0), (17.326, 105, 1), (17.569, 111, 1), (17.685, 114, 1), (17.807, 117, 1),
            (17.908, 119, 1), (18.026, 122, 1), (19.111, 124, 1), (20.749, 125, 0), (21.366, 125, 0),
            (24.639, 125, 0)]


def test_feed_replay_v1_shake():
    feed = feed_of(*(moving(q, t) if m else still(q, t) for t, q, m in V1_SHAKE))
    assert len(feed.buffer) == 1 + 7 * 2 + 1
    assert (feed.blocks_heard, feed.blocks_sent) == (9, 22)
    assert (np.diff(times(feed)) > 0).all()
    # Unbroken, except after the first rest (15.9 s, but never 5 s without an advert).
    assert [i for i, gap in enumerate(gaps(feed)) if gap] == [1]
    first, second = feed.holds(25.0)
    assert (first.t0, first.t1) == pytest.approx((1.385, 17.306))
    assert (second.t0, second.t1) == pytest.approx((20.749, 25.0))
