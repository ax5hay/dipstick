"""Talking to the adapter: a good one, a cheap one, and one that is falling over."""

import pytest

from dipstick.elm import Adapter, AdapterError, Address, NoCar, NoReply, UnsupportedProtocol
from dipstick.safety import ForbiddenCommand
from dipstick.simulator import CLONE_REFUSES
from dipstick.transports import ConnectionLost


def test_start_reports_the_adapter_and_the_car(connect):
    info = connect().start()
    assert info.identity == "ELM327 v1.5"
    assert info.voltage == 14.1
    assert info.protocol == "CAN, 11-bit, 500 kbit/s"
    assert info.refused == []


def test_a_clone_that_refuses_optional_commands_still_works(connect):
    adapter = connect(refuses=CLONE_REFUSES)
    info = adapter.start()
    assert set(info.refused) == {"AT@1", "ATAT1", "ATIGN", "ATPPS"}
    assert adapter.query("010C")["7E8"][:2] == b"\x41\x0c"


def test_an_adapter_that_cannot_show_who_answered_is_refused(connect):
    with pytest.raises(AdapterError, match="ATH1"):
        connect(refuses=frozenset({"ATH1"})).start()


def test_ignition_off_is_explained(connect):
    with pytest.raises(NoCar, match="ignition"):
        connect(ignition=False).start()


def test_a_protocol_cars_do_not_use_is_explained(connect):
    with pytest.raises(UnsupportedProtocol):
        connect(protocol="A").start()


def test_query_returns_one_payload_per_ecu(connect):
    adapter = connect()
    adapter.start()
    assert set(adapter.query("0100")) == {"7E8", "7E9"}


def test_no_data_is_an_empty_answer_not_an_error(connect):
    adapter = connect()
    adapter.start()
    assert adapter.query("0152") == {}


def test_a_garbled_reply_is_asked_again(connect):
    adapter = connect(garbles={"010C": 1})
    adapter.start()
    assert adapter.query("010C")["7E8"] == bytes.fromhex("410C0C80")


def test_a_reply_that_stays_garbled_is_reported(connect):
    adapter = connect(garbles={"010C": 99})
    adapter.start()
    with pytest.raises(NoReply):
        adapter.query("010C")


def test_a_reply_lost_once_is_asked_again(connect):
    adapter = connect(silent={"010C": 1})
    adapter.start()
    assert adapter.query("010C")["7E8"] == bytes.fromhex("410C0C80")


def test_a_late_answer_is_never_taken_for_the_next_one(connect):
    adapter = connect(late={"0105"})
    adapter.start()
    assert adapter.query("0105")["7E8"] == bytes.fromhex("41057B")
    # The adapter now answers this with a leftover coolant temperature first.
    assert adapter.query("010C")["7E8"] == bytes.fromhex("410C0C80")


def test_losing_the_link_is_its_own_error(connect):
    adapter = connect(drops_after=14)
    with pytest.raises(ConnectionLost):
        adapter.start()
        for _ in range(20):
            adapter.query("010C")


def test_forbidden_commands_never_reach_the_wire(connect):
    adapter = connect()
    adapter.start()
    before = list(adapter.transport.elm.received)
    with pytest.raises(ForbiddenCommand):
        adapter.query("04")
    assert adapter.transport.elm.received == before


def test_everything_said_is_kept_in_the_transcript(connect):
    adapter = connect()
    adapter.start()
    adapter.query("010C")
    assert ("010C", ["7E804410C0C80AAAAAA"]) in adapter.transcript


def test_an_adapter_that_never_answers_is_explained(connect):
    with pytest.raises(NoReply, match="plugged in"):
        connect(silent={"ATZ": 99}).start()


class Script:
    """An adapter that says exactly what a test tells it to. Settings are accepted unless listed."""

    name = "script"

    def __init__(self, **answers):
        self.answers = {"ATDPN": "A6", "0100": "7E8064100BE3FA813"} | answers
        self.sent = []

    def write(self, data):
        self.sent.append(data.decode().strip())

    def read_until(self, end, timeout):
        answer = self.answers.get(self.sent[-1], "OK" if self.sent[-1].startswith("AT") else "NO DATA")
        if isinstance(answer, list):
            answer = answer.pop(0) if len(answer) > 1 else answer[0]
        return answer.encode() + b"\r\r>"

    def discard(self): ...

    def close(self): ...


def started(**answers):
    adapter = Adapter(Script(**answers))
    adapter.start()
    adapter.transport.sent.clear()
    return adapter


ENGINE = Address("7E0", "7E8")


def _sum(text):
    data = bytes.fromhex(text)
    return (data + bytes([sum(data) & 0xFF])).hex().upper()


def test_an_older_car_is_read_like_a_new_one():
    adapter = started(
        ATDPN="A3", **{"0100": "BUS INIT: OK\r" + _sum("486B104100BE3EA811"), "010C": _sum("486B10410C1AF8")}
    )
    assert adapter.query("010C") == {"10": bytes.fromhex("410C1AF8")}


def test_asks_one_computer_and_only_listens_to_it():
    adapter = started(**{"22F187": "7E80662F187414243"})
    assert adapter.ask(ENGINE, "22F187") == b"\x62\xf1\x87ABC"
    assert adapter.transport.sent == ["ATSH7E0", "ATCRA7E8", "ATFCSM0", "22F187"]
    adapter.ask(ENGINE, "22F187")
    assert adapter.transport.sent[4:] == ["22F187"]  # it is still listening to that one


def test_a_maker_with_its_own_numbering_needs_its_own_flow_control():
    adapter = started(**{"222A07": "77A05622A071F40"})
    assert adapter.ask(Address("710", "77A"), "222A07") == bytes.fromhex("622A071F40")
    assert adapter.transport.sent[:5] == ["ATSH710", "ATCRA77A", "ATFCSH710", "ATFCSD300000", "ATFCSM1"]


def test_long_addresses():
    adapter = started(ATDPN="A7", **{"0100": "18DAF110064100BE3FA813", "22F186": "18DAF1100462F18601"})
    assert adapter.ask(Address("18DA10F1", "18DAF110"), "22F186") == bytes.fromhex("62F18601")
    assert adapter.transport.sent[:3] == ["ATCP18", "ATSHDA10F1", "ATCRA18DAF110"]


def test_everyone_is_asked_again_after_asking_one():
    adapter = started(**{"22F187": "7E80662F187414243", "010C": "7E804410C0C80"})
    adapter.ask(ENGINE, "22F187")
    adapter.transport.sent.clear()
    assert adapter.query("010C") == {"7E8": bytes.fromhex("410C0C80")}
    assert adapter.transport.sent == ["ATSH7DF", "ATCRA", "ATFCSM0", "010C"]


def test_wait_is_not_an_answer():
    together = started(**{"22F187": "7E8037F2278\r7E80662F187414243"})
    assert together.ask(ENGINE, "22F187") == b"\x62\xf1\x87ABC"
    apart = started(**{"22F187": ["7E8037F2278", "7E80662F187414243"]})
    assert apart.ask(ENGINE, "22F187") == b"\x62\xf1\x87ABC"


def test_a_refusal_keeps_its_reason():
    adapter = started(**{"22F187": "7E8037F2231"})
    assert adapter.ask(ENGINE, "22F187") is None
    assert adapter.refusal == 0x31
    assert adapter.ask(ENGINE, "22F189") is None  # no answer at all
    assert adapter.refusal is None


def test_an_adapter_that_cannot_choose_a_computer_is_explained():
    with pytest.raises(AdapterError, match="one computer"):
        started(ATSH7E0="?").ask(ENGINE, "22F187")


def test_knocking_finds_out_which_address_replies():
    adapter = started(**{"22F186": "77A037F2231"})
    assert adapter.knock("710") == ["77A"]
    assert adapter.transport.sent == ["ATSH710", "ATCRA7XX", "22F186"]


def test_an_empty_frame_is_damage_not_a_crash():
    adapter = started(**{"22F187": "7E80000000000000000", "010C": "7E80000000000000000"})
    with pytest.raises(NoReply):
        adapter.ask(ENGINE, "22F187")
    with pytest.raises(NoReply):
        adapter.query("010C")
