"""Tests for csv_logger.py. Run from gui_script/:  python -m pytest"""

import csv
from datetime import datetime

import pytest

from ra0l1_viewer.csv_logger import HEADER, CsvLogger, new_log_path
from ra0l1_viewer.protocol import COMPANY_ID, AccelPacket, AccelSample, Advert, UnknownPacket, parse_advert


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
