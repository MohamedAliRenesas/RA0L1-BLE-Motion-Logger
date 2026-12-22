"""Tests for protocol.py. Run from gui_script/:  python -m pytest"""

import pytest

from ra0l1_viewer.protocol import (
    COMPANY_ID,
    V1_LEN,
    V1_PLACEHOLDER,
    V1_RATE_HZ,
    AccelPacket,
    AccelSample,
    NoDataPacket,
    UnknownPacket,
    encode_v0,
    encode_v1,
    is_ra0l1,
    parse_advert,
    parse_manufacturer_data,
    seq_delta,
)


def sample_of(raw_hex: str) -> AccelSample:
    p = parse_manufacturer_data(bytes.fromhex(raw_hex))
    assert isinstance(p, AccelPacket)
    assert p.version == 0
    assert len(p.samples) == 1
    return p.samples[0]


# --- v0 decoding -----------------------------------------------------------

def test_one_g_on_z():
    s = sample_of("00 00 00 00 00 40")
    assert (s.x, s.y, s.z) == (0, 0, 16384)
    assert s.g == (0.0, 0.0, 1.0)


def test_hardware_vector_flat_board():
    # Seen from the real board lying flat during the first hardware check.
    s = sample_of("ee 05 8a 04 00 40")
    assert (s.x, s.y, s.z) == (1518, 1162, 16384)


def test_hardware_vector_negative_axis():
    s = sample_of("8e 06 82 f7 8a 41")
    assert (s.x, s.y, s.z) == (1678, -2174, 16778)
    gx, gy, gz = s.g
    assert gx == pytest.approx(0.1024, abs=1e-4)
    assert gy == pytest.approx(-0.1327, abs=1e-4)
    assert gz == pytest.approx(1.0240, abs=1e-4)


def test_little_endian_order():
    # 0x0102 little-endian is 02 01
    s = sample_of("02 01 00 00 00 00")
    assert s.x == 0x0102


def test_placeholder_is_no_data():
    p = parse_manufacturer_data(b"\xff" * 6)
    assert p == NoDataPacket(version=0)


# --- saturation ------------------------------------------------------------

def test_positive_saturation_flagged():
    # Z pinned at 0x7FFF, as seen when shaking the board.
    s = sample_of("82 4c a8 10 ff 7f")
    assert s.z == 32767
    assert s.clipped == (False, False, True)
    assert s.any_clipped


def test_negative_saturation_flagged():
    s = sample_of("00 80 00 00 00 00")
    assert s.x == -32768
    assert s.clipped == (True, False, False)


def test_near_limit_not_clipped():
    s = sample_of("fe 7f 01 80 00 00")  # 32766, -32767
    assert (s.x, s.y) == (32766, -32767)
    assert not s.any_clipped


# --- v1 decoding -----------------------------------------------------------

# Payloads captured from the real board.
V1_MOVING = "01 26 01 de 06 7c ff c6 42 ba 01 34 01 fc 3f"
V1_STILL = "01 27 00 64 01 c2 fe c6 40 64 01 c2 fe c6 40"
V1_CLIPPED = "01 12 01 d0 1f b4 00 d4 78 7a 2c 14 0f ff 7f"
V1_SEQ_0_AFTER_WRAP = "01 00 01 94 f6 5a fd ea 22 02 f1 00 03 86 20"


def v1_packet(raw_hex: str) -> AccelPacket:
    p = parse_manufacturer_data(bytes.fromhex(raw_hex))
    assert isinstance(p, AccelPacket)
    assert p.version == 1
    return p


def test_v1_moving_block():
    p = v1_packet(V1_MOVING)
    assert p.seq == 38
    assert p.moving is True
    assert p.motion == 0x01
    assert p.rate_hz == V1_RATE_HZ
    assert p.samples == (AccelSample(1758, -132, 17094), AccelSample(442, 308, 16380))


def test_v1_still_block_is_one_sample():
    p = v1_packet(V1_STILL)
    assert p.seq == 39
    assert p.moving is False
    assert p.motion == 0x00
    assert p.samples == (AccelSample(356, -318, 16582),)
    assert p.samples[0].g == pytest.approx((0.02, -0.02, 1.01), abs=0.005)
    assert p.sample_times(5.0) == [5.0]


def test_v1_clipped_sample():
    p = v1_packet(V1_CLIPPED)
    assert p.seq == 18
    older, newer = p.samples
    assert not older.any_clipped
    assert newer.z == 32767
    assert newer.clipped == (False, False, True)


def test_v1_motion_0_with_two_different_samples_keeps_both():
    # A later firmware may send a block with motion = 0 and two real samples.
    p = v1_packet("01 27 00 64 01 c2 fe c6 40 65 01 c2 fe c6 40")
    assert p.moving is False
    assert len(p.samples) == 2


def test_v1_moving_block_with_identical_samples_keeps_both():
    p = v1_packet("01 27 01 64 01 c2 fe c6 40 64 01 c2 fe c6 40")
    assert p.moving is True
    assert len(p.samples) == 2


def test_v1_placeholder_is_no_data():
    raw = bytes.fromhex("01 00 00" + " 00" * 12)
    assert raw == V1_PLACEHOLDER
    assert parse_manufacturer_data(raw) == NoDataPacket(version=1)


def test_v1_real_block_with_seq_0_is_not_a_placeholder():
    p = v1_packet(V1_SEQ_0_AFTER_WRAP)
    assert p.seq == 0
    assert p.samples == (AccelSample(-2412, -678, 8938), AccelSample(-3838, 768, 8326))


def test_v1_still_block_with_seq_0_is_not_a_placeholder():
    p = v1_packet("01 00 00 64 01 c2 fe c6 40 64 01 c2 fe c6 40")
    assert p.seq == 0
    assert len(p.samples) == 1


@pytest.mark.parametrize("motion, moving", [(0xFF, True), (0x03, True), (0xFE, False), (0x02, False)])
def test_v1_reserved_motion_bits_kept_but_ignored(motion, moving):
    p = v1_packet(f"01 27 {motion:02x} 64 01 c2 fe c6 40 64 01 c2 fe c6 40")
    assert p.motion == motion
    assert p.moving is moving
    assert len(p.samples) == (2 if moving else 1)


def test_v0_has_no_seq_or_motion():
    p = parse_manufacturer_data(bytes.fromhex("00 00 00 00 00 40"))
    assert (p.seq, p.moving, p.motion) == (None, None, None)


# --- unknown payloads ------------------------------------------------------

@pytest.mark.parametrize(
    "raw_hex",
    [
        "",
        "00 00 00 00 00",  # 5 bytes, truncated v0
        "01 02 05 10 27 00 00",  # version 1, but 7 bytes
        V1_MOVING[:-3],  # version 1, one byte short
        V1_MOVING + " 00",  # version 1, one byte long
        "02" + V1_MOVING[2:],  # right length, unknown version
        "00" + V1_MOVING[2:],
    ],
)
def test_other_lengths_and_versions_are_unknown(raw_hex):
    raw = bytes.fromhex(raw_hex)
    assert parse_manufacturer_data(raw) == UnknownPacket(raw=raw)


def test_v0_is_recognised_by_length_alone():
    # A v0 sample can start with 0x01; that isn't a version byte.
    assert sample_of("01 00 00 00 00 40") == AccelSample(1, 0, 16384)


# --- device matching -------------------------------------------------------

def test_match_needs_name_and_company_id():
    data = {COMPANY_ID: bytes(6)}
    assert is_ra0l1("RA0L1", data)
    assert not is_ra0l1("Other", data)  # another Renesas device
    assert not is_ra0l1(None, data)
    assert not is_ra0l1("RA0L1", {0x004C: bytes(6)})  # right name, other company


def test_parse_advert_ignores_other_devices():
    assert parse_advert("Other", {COMPANY_ID: bytes(6)}, -50, 1.0) is None


def test_parse_advert_fields():
    raw = bytes.fromhex("00 00 00 00 00 40")
    adv = parse_advert("RA0L1", {COMPANY_ID: raw}, -51, 12.5, "48:23:35:09:C9:45")
    assert adv is not None
    assert adv.t == 12.5
    assert adv.rssi == -51
    assert adv.raw == raw
    assert adv.address == "48:23:35:09:C9:45"
    assert isinstance(adv.payload, AccelPacket)


# --- encode (simulator helper) ---------------------------------------------

def test_encode_roundtrip_and_clamp():
    assert encode_v0(0, 0, 16384) == bytes.fromhex("00 00 00 00 00 40")
    assert encode_v0(40000, -40000, 0) == bytes.fromhex("ff 7f 00 80 00 00")


@pytest.mark.parametrize(
    "raw_hex, args",
    [
        (V1_MOVING, (38, 1, (1758, -132, 17094), (442, 308, 16380))),
        (V1_STILL, (39, 0, (356, -318, 16582))),  # one sample fills both slots
        (V1_CLIPPED, (18, 1, (8144, 180, 30932), (11386, 3860, 40000))),  # Z clamped
    ],
)
def test_encode_v1_matches_hardware(raw_hex, args):
    raw = encode_v1(*args)
    assert len(raw) == V1_LEN == 15
    assert raw == bytes.fromhex(raw_hex)


def test_encode_v1_seq_wraps():
    assert encode_v1(256, 1, (0, 0, 1))[1] == 0
    assert encode_v1(255, 1, (0, 0, 1))[1] == 255


# --- timestamps and sequence numbers ---------------------------------------

def test_v0_sample_time_is_arrival_time():
    p = parse_manufacturer_data(bytes.fromhex("00 00 00 00 00 40"))
    assert p.sample_times(5.0) == [5.0]


def test_v1_older_sample_is_20_ms_before_arrival():
    assert v1_packet(V1_MOVING).sample_times(10.0) == pytest.approx([9.98, 10.0])


def test_multi_sample_times_oldest_first():
    s = AccelSample(0, 0, 0)
    p = AccelPacket(version=1, samples=(s, s, s), seq=0, rate_hz=25.0)
    assert p.sample_times(10.0) == pytest.approx([9.92, 9.96, 10.0])


@pytest.mark.parametrize(
    "prev, cur, delta",
    [
        (10, 11, 1),  # next packet
        (7, 7, 0),  # same packet heard again
        (255, 0, 1),  # wraparound
        (254, 1, 3),  # wraparound with 2 missed
        (10, 14, 4),  # 3 missed
    ],
)
def test_seq_delta(prev, cur, delta):
    assert seq_delta(prev, cur) == delta
