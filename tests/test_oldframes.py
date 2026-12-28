"""Replies from cars built before CAN: three header bytes, up to seven of data, and a checksum."""

import pytest

from dipstick.frames import GarbledReply
from dipstick.oldframes import assemble_old, crc
from dipstick.pids import decode_faults


def summed(text):
    data = bytes.fromhex(text)
    return (data + bytes([sum(data) & 0xFF])).hex().upper()


def with_crc(text):
    data = bytes.fromhex(text)
    return (data + bytes([crc(data)])).hex().upper()


def test_crc_matches_the_published_check_value():
    assert crc(b"123456789") == 0x4B  # CRC-8/SAE-J1850, from the catalogue of CRC algorithms


def test_one_line_with_a_sum():
    assert assemble_old([summed("486B10410C1AF8")], "sum") == {"10": bytes.fromhex("410C1AF8")}


def test_one_line_with_a_crc_and_spaces():
    line = " ".join(f"{byte:02X}" for byte in bytes.fromhex(with_crc("416B10410C1AF8")))
    assert assemble_old([line], "crc") == {"10": bytes.fromhex("410C1AF8")}


def test_two_computers():
    lines = [summed("486B104100BE3EA811"), summed("486B184100800000" + "00")]
    assert set(assemble_old(lines, "sum")) == {"10", "18"}


def test_fault_codes_gain_the_count_a_newer_car_would_send():
    lines = [summed("486B1043013301710300"), summed("486B1043042000000000")]
    payload = assemble_old(lines, "sum")["10"]
    assert payload == bytes.fromhex("4304" + "0133" + "0171" + "0300" + "0420")
    assert decode_faults(payload[1:]) == ["P0133", "P0171", "P0300", "P0420"]


def test_no_fault_codes_is_a_count_of_nothing():
    assert assemble_old([summed("486B1043000000000000")], "sum") == {"10": b"\x43\x00"}


def test_numbered_lines_are_joined():
    text = b"\0\0\0" + b"SIMULATEDCAR00001"
    lines = [summed("486B104902" + f"{n + 1:02X}" + text[n * 4 : n * 4 + 4].hex()) for n in range(5)]
    assert assemble_old(lines, "sum")["10"] == b"\x49\x02\x01" + text


def test_a_missing_numbered_line_is_not_guessed():
    lines = [summed("486B10490201000000" + "53"), summed("486B10490203554C4154")]
    with pytest.raises(GarbledReply):
        assemble_old(lines, "sum")


@pytest.mark.parametrize("header", ["84F110", "80F11004"])
def test_kwp_puts_the_length_in_the_header(header):
    assert assemble_old([summed(header + "410C1AF8")], "sum") == {"10": bytes.fromhex("410C1AF8")}


def test_kwp_with_the_wrong_length_is_damaged():
    with pytest.raises(GarbledReply):
        assemble_old([summed("85F110410C1AF8")], "sum")


@pytest.mark.parametrize("line", ["486B10410C1AF800", "486B", "", "<DATA ERROR", "486B10410C1AF"])
def test_damage_is_noticed(line):
    with pytest.raises(GarbledReply):
        assemble_old([line], "sum")
