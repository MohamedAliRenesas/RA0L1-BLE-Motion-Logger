"""Tests for csv_logger.py. Run from gui_script/:  python -m pytest"""

import csv
from datetime import datetime

import pytest

from ra0l1_viewer.csv_logger import HEADER, CsvLogger, new_log_path
from ra0l1_viewer.protocol import (
    COMPANY_ID,
    AccelPacket,
    AccelSample,
    Advert,
    UnknownPacket,
    encode_v1,
    parse_advert,
)


def advert(raw_hex: str, t: float, rssi: int | None = -50) -> Advert:
    adv = parse_advert("RA0L1", {COMPANY_ID: bytes.fromhex(raw_hex)}, rssi, t)
    assert adv is not None
    return adv


def read_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_new_log_path_is_unique(tmp_path):
    stamp = datetime(2026, 12, 18, 14, 30, 5)
    first = new_log_path(tmp_path, stamp)
    assert first.name == "ra0l1_20261218_143005.csv"
    first.touch()
    second = new_log_path(tmp_path, stamp)
    assert second.name == "ra0l1_20261218_143005_2.csv"


def test_header_and_accel_row(tmp_path):
    path = tmp_path / "log.csv"
    with CsvLogger(path, t0=100.0) as log:
        log.write(advert("ee 05 8a 04 00 40", t=101.25, rssi=-51))
    with open(path, newline="", encoding="utf-8") as f:
        assert next(csv.reader(f)) == HEADER
    (row,) = read_rows(path)
    assert row["t_s"] == "1.250"
    assert row["rssi_dbm"] == "-51"
    assert row["version"] == "0"
    assert row["kind"] == "accel"
    assert row["raw_hex"] == "ee 05 8a 04 00 40"
    assert (row["x"], row["y"], row["z"]) == ("1518", "1162", "16384")
    assert row["z_g"] == "1.00000"
    assert row["clipped"] == ""
    # ISO 8601 with milliseconds and a UTC offset
    parsed = datetime.fromisoformat(row["pc_time"])
    assert parsed.tzinfo is not None


def test_clipped_axes_listed(tmp_path):
    path = tmp_path / "log.csv"
    with CsvLogger(path, t0=0.0) as log:
        log.write(advert("00 80 00 00 ff 7f", t=1.0))  # x = -32768, z = 32767
    (row,) = read_rows(path)
    assert row["clipped"] == "xz"


def test_placeholder_and_unknown_rows(tmp_path):
    path = tmp_path / "log.csv"
    with CsvLogger(path, t0=0.0) as log:
        log.write(advert("ff ff ff ff ff ff", t=1.0))
        log.write(advert("01 02 05", t=2.0, rssi=None))
        assert log.rows == 2
    no_data, unknown = read_rows(path)
    assert no_data["kind"] == "no_data" and no_data["version"] == "0"
    assert no_data["x"] == "" and no_data["z_g"] == ""
    assert unknown["kind"] == "unknown" and unknown["version"] == ""
    assert unknown["rssi_dbm"] == ""
    assert unknown["raw_hex"] == "01 02 05"


def test_repeats_are_logged(tmp_path):
    path = tmp_path / "log.csv"
    with CsvLogger(path, t0=0.0) as log:
        for t in (1.0, 1.8, 2.6):
            log.write(advert("00 00 00 00 00 40", t=t))
    assert len(read_rows(path)) == 3


def test_multi_sample_packet_one_row_per_sample(tmp_path):
    path = tmp_path / "log.csv"
    s = AccelSample(0, 0, 16384)
    packet = AccelPacket(version=1, samples=(s, s), seq=7, rate_hz=25.0)
    adv = Advert(t=10.0, rssi=-50, raw=b"\x01", payload=packet)
    with CsvLogger(path, t0=0.0) as log:
        log.write(adv)
    rows = read_rows(path)
    assert [r["t_s"] for r in rows] == ["9.960", "10.000"]


# --- v1 --------------------------------------------------------------------

# Payloads captured from the real board.
V1_MOVING = "01 26 01 de 06 7c ff c6 42 ba 01 34 01 fc 3f"
V1_STILL = "01 27 00 64 01 c2 fe c6 40 64 01 c2 fe c6 40"


def test_new_columns_are_last():
    # Existing column positions must not move.
    assert HEADER[:13] == ["pc_time", "t_s", "rssi_dbm", "version", "kind", "raw_hex",
                           "x", "y", "z", "x_g", "y_g", "z_g", "clipped"]
    assert HEADER[13:] == ["seq", "motion", "new_block"]


def test_v1_moving_block_logs_two_rows(tmp_path):
    path = tmp_path / "log.csv"
    with CsvLogger(path, t0=0.0) as log:
        log.write(advert(V1_MOVING, t=10.0))
        assert log.rows == 2
    older, newer = read_rows(path)
    assert (older["t_s"], newer["t_s"]) == ("9.980", "10.000")
    assert (older["x"], older["y"], older["z"]) == ("1758", "-132", "17094")
    assert (newer["x"], newer["y"], newer["z"]) == ("442", "308", "16380")
    for row in (older, newer):
        assert (row["version"], row["kind"], row["raw_hex"]) == ("1", "accel", V1_MOVING)
        assert (row["seq"], row["motion"], row["new_block"]) == ("38", "1", "1")


def test_v1_still_block_logs_one_row(tmp_path):
    path = tmp_path / "log.csv"
    with CsvLogger(path, t0=0.0) as log:
        log.write(advert(V1_STILL, t=12.0))
    (row,) = read_rows(path)
    assert (row["t_s"], row["x"], row["y"], row["z"]) == ("12.000", "356", "-318", "16582")
    assert (row["seq"], row["motion"], row["new_block"]) == ("39", "0", "1")


def test_v1_repeats_are_logged_and_marked(tmp_path):
    path = tmp_path / "log.csv"
    with CsvLogger(path, t0=0.0) as log:
        for raw, t in [(V1_MOVING, 1.0), (V1_MOVING, 1.8), (V1_STILL, 3.0), (V1_STILL, 3.8), (V1_STILL, 4.6)]:
            log.write(advert(raw, t=t))
    rows = read_rows(path)
    assert [(r["seq"], r["new_block"]) for r in rows] == [
        ("38", "1"), ("38", "1"), ("38", "0"), ("38", "0"), ("39", "1"), ("39", "0"), ("39", "0")]


def test_v1_same_seq_with_other_samples_is_new(tmp_path):
    path = tmp_path / "log.csv"
    with CsvLogger(path, t0=0.0) as log:
        log.write(advert(encode_v1(9, 0, (0, 0, 16000)).hex(), t=0.0))
        log.write(advert(encode_v1(9, 0, (0, 0, 17000)).hex(), t=10.3))
    assert [r["new_block"] for r in read_rows(path)] == ["1", "1"]


def test_v1_new_block_starts_over_in_each_file(tmp_path):
    # Recording again during the same rest: the resting row is new to that file.
    for name in ("a.csv", "b.csv"):
        with CsvLogger(tmp_path / name, t0=0.0) as log:
            log.write(advert(V1_STILL, t=1.0))
        assert [r["new_block"] for r in read_rows(tmp_path / name)] == ["1"]


def test_v1_reserved_motion_bits_are_logged(tmp_path):
    path = tmp_path / "log.csv"
    with CsvLogger(path, t0=0.0) as log:
        log.write(advert(encode_v1(5, 0xFE, (0, 0, 16384)).hex(), t=0.0))
    (row,) = read_rows(path)
    assert row["motion"] == "254"


def test_v1_placeholder_row(tmp_path):
    path = tmp_path / "log.csv"
    with CsvLogger(path, t0=0.0) as log:
        log.write(advert("01 00 00" + " 00" * 12, t=1.0))
    (row,) = read_rows(path)
    assert (row["version"], row["kind"], row["x"]) == ("1", "no_data", "")
    assert (row["seq"], row["motion"], row["new_block"]) == ("", "", "")


def test_v0_and_unknown_leave_the_v1_columns_empty(tmp_path):
    path = tmp_path / "log.csv"
    with CsvLogger(path, t0=0.0) as log:
        log.write(advert("00 00 00 00 00 40", t=1.0))
        log.write(advert("01 02 05", t=2.0))
    for row in read_rows(path):
        assert (row["seq"], row["motion"], row["new_block"]) == ("", "", "")


# --- the file --------------------------------------------------------------

def test_never_overwrites(tmp_path):
    path = tmp_path / "log.csv"
    path.write_text("keep me")
    with pytest.raises(FileExistsError):
        CsvLogger(path)
    assert path.read_text() == "keep me"


def test_rows_on_disk_before_close(tmp_path):
    # Line buffering: data survives even if the app dies before close().
    path = tmp_path / "log.csv"
    log = CsvLogger(path, t0=0.0)
    log.write(advert("00 00 00 00 00 40", t=1.0))
    assert len(read_rows(path)) == 1
    log.close()


def test_unknown_payload_type_is_unknown_packet():
    assert isinstance(advert("01 02 05", t=0.0).payload, UnknownPacket)
