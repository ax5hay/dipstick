"""Turning an ELM327's lines of hex into one payload per ECU."""

import pytest

from dipstick.frames import GarbledReply, assemble


def test_single_frame_drops_the_padding():
    assert assemble(["7E804410C0C80AAAAAA"], id_length=3) == {"7E8": bytes.fromhex("410C0C80")}


def test_spaces_make_no_difference():
    assert assemble(["7E8 04 41 0C 0C 80"], id_length=3) == {"7E8": bytes.fromhex("410C0C80")}


def test_two_ecus_answer_separately():
    replies = assemble(["7E8064100BE3EB811", "7E906410080000001"], id_length=3)
    assert replies == {"7E8": bytes.fromhex("4100BE3EB811"), "7E9": bytes.fromhex("410080000001")}


LONG = ["7E8101449020153494D", "7E821554C4154454443", "7E82241523030303031"]


def test_long_reply_is_joined():
    assert assemble(LONG, id_length=3)["7E8"] == bytes.fromhex("490201") + b"SIMULATEDCAR00001"


def test_long_reply_arriving_out_of_order_is_joined():
    assert assemble([LONG[0], LONG[2], LONG[1]], id_length=3) == assemble(LONG, id_length=3)


def test_interleaved_long_replies_do_not_mix():
    other = [line.replace("7E8", "7E9", 1) for line in LONG]
    mixed = [line for pair in zip(LONG, other, strict=True) for line in pair]
    replies = assemble(mixed, id_length=3)
    assert replies["7E8"] == replies["7E9"] == assemble(LONG, id_length=3)["7E8"]


def test_sequence_number_wraps_after_fifteen():
    body = bytes(range(120))
    lines = ["7E8" + f"1{len(body):03X}" + body[:6].hex()]
    rest = body[6:]
    for i in range(0, len(rest), 7):
        lines.append("7E8" + f"2{(i // 7 + 1) % 16:X}" + rest[i : i + 7].hex())
    assert assemble(lines, id_length=3)["7E8"] == body


def test_29_bit_addresses():
    assert assemble(["18DAF11004410C0C80"], id_length=8) == {"18DAF110": bytes.fromhex("410C0C80")}


@pytest.mark.parametrize(
    "lines",
    [
        ["7E804410C0"],  # cut short
        ["7E80441ZZ0C80"],  # not hex
        ["7E8"],  # no data at all
        [LONG[0], LONG[2]],  # a frame lost from the middle
        [LONG[1]],  # the start was lost
    ],
)
def test_damaged_replies_are_refused_not_guessed(lines):
    with pytest.raises(GarbledReply):
        assemble(lines, id_length=3)
