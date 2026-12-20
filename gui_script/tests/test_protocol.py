"""Tests for protocol.py. Run from gui_script/:  python -m pytest"""

import pytest

from ra0l1_viewer.protocol import (
    COMPANY_ID,
    AccelPacket,
    AccelSample,
    NoDataPacket,
    UnknownPacket,
    encode_v0,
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


# --- length dispatch (v0 vs v1 / unknown) ----------------------------------

@pytest.mark.parametrize(
    "raw_hex",
    [
        "",
        "01 02 05 10 27 00 00",  # v1-shaped steps packet (7 bytes)
        "01 01 05 00 00 00 00 00 40 00 00 00 00 00 40",  # v1-shaped accel, N=2 (15 bytes)
        "00 00 00 00 00",  # 5 bytes, truncated v0
    ],
)
def test_non_v0_lengths_are_unknown(raw_hex):
    raw = bytes.fromhex(raw_hex)
    assert parse_manufacturer_data(raw) == UnknownPacket(raw=raw)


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


# --- timestamps and sequence numbers (v1 helpers) --------------------------

def test_v0_sample_time_is_arrival_time():
    p = parse_manufacturer_data(bytes.fromhex("00 00 00 00 00 40"))
    assert p.sample_times(5.0) == [5.0]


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
