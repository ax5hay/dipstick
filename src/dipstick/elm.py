"""The ELM327's side of the conversation: set it up, ask, and make sure the answer fits the question."""

import contextlib
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import partial

from dipstick.frames import GarbledReply, assemble
from dipstick.oldframes import Checksum, assemble_old
from dipstick.safety import check
from dipstick.transports import Transport, TransportTimeout

PROMPT = b">"
ATTEMPTS = 3
REPLY_TIMEOUT = 3.0
RESET_TIMEOUT = 5.0
SEARCH_TIMEOUT = 20.0  # the first question makes the adapter try each protocol in turn

# Protocol number: what to call it, and how many hex digits an address takes.
_CAN = {
    "6": ("CAN, 11-bit, 500 kbit/s", 3),
    "7": ("CAN, 29-bit, 500 kbit/s", 8),
    "8": ("CAN, 11-bit, 250 kbit/s", 3),
    "9": ("CAN, 29-bit, 250 kbit/s", 8),
}

# What cars spoke before CAN, and how each line of a reply is checked.
_OLD: dict[str, tuple[str, Checksum]] = {
    "1": ("SAE J1850 PWM", "crc"),
    "2": ("SAE J1850 VPW", "crc"),
    "3": ("ISO 9141-2", "sum"),
    "4": ("ISO 14230-4, slow start", "sum"),
    "5": ("ISO 14230-4, fast start", "sum"),
}

REFUSED = 0x7F
WAIT = 0x78  # "I heard you, the answer is coming"


class AdapterError(Exception):
    """The adapter answered, but not in a way that can be used."""


class NoReply(AdapterError):
    """No usable answer, even after asking again."""


class NoCar(AdapterError):
    """The adapter works, but no car answers through it."""

    def __init__(self) -> None:
        super().__init__("The adapter is fine but the car is not answering. Is the ignition on?")


class UnsupportedProtocol(AdapterError):
    """The car speaks something dipstick does not."""


class NotAddressable(AdapterError):
    """Computers in the car cannot be asked one by one, because of the adapter or the car's age."""


@dataclass(frozen=True)
class Address:
    """One computer in the car: where questions go, and where its answers come from."""

    request: str
    reply: str


@dataclass
class AdapterInfo:
    identity: str = ""
    voltage: float | None = None
    protocol: str = ""
    refused: list[str] = field(default_factory=list)
    """Optional commands it did not understand. A genuine, recent ELM327 refuses none of them."""


class Adapter:
    def __init__(self, transport: Transport) -> None:
        self.transport = transport
        self.transcript: list[tuple[str, list[str]]] = []
        self.refusal: int | None = None
        """Why the last computer asked on its own said no. None if it did not say."""
        self.long_addresses: bool | None = None
        """Whether addresses have 29 bits. None on a car from before CAN, whose computers have no address."""
        self._assemble: Callable[[list[str]], dict[str, bytes]] = partial(assemble, id_length=3)
        self._asking: Address | str | None = None

    def start(self) -> AdapterInfo:
        """Reset the adapter, set the reply format, and find the car."""
        info = AdapterInfo()
        self._reset()
        for command in ("ATE0", "ATL0", "ATS0", "ATH1"):
            if self._setting(command) is None and command != "ATS0":  # spaces are easy to strip
                raise AdapterError(
                    f"This adapter does not understand {command}, which a scan cannot do without"
                )

        def optional(command: str) -> str:
            answer = self._setting(command)
            if answer is None:
                info.refused.append(command)
            return answer or ""

        optional("ATAT1")
        optional("ATSP0")
        info.identity = optional("ATI")
        optional("AT@1")
        if volts := re.search(r"\d+(?:\.\d+)?", optional("ATRV")):
            info.voltage = float(volts[0])
        optional("ATIGN")
        optional("ATPPS")

        # Read as text first: until the protocol is known, so is not the length of an address.
        found = " ".join(self.send("0100", SEARCH_TIMEOUT))
        if "UNABLE" in found or "NO DATA" in found or "ERROR" in found:
            raise NoCar
        number = " ".join(self.send("ATDPN")).removeprefix("A")
        if number in _CAN:
            info.protocol, length = _CAN[number]
            self._assemble = partial(assemble, id_length=length)
            self.long_addresses = length == 8
        elif number in _OLD:
            info.protocol, checksum = _OLD[number]
            self._assemble = partial(assemble_old, checksum=checksum)
        else:
            raise UnsupportedProtocol(
                f"dipstick does not speak this car's language (adapter protocol {number or 'unknown'})"
            )
        return info

    def query(self, command: str) -> dict[str, bytes]:
        """Ask the car, and return each ECU's payload. Empty if no ECU has an answer."""
        self._everyone()
        problem = "no reply"
        for _ in range(ATTEMPTS):
            try:
                lines = self.send(command)
                text = " ".join(lines)
                if "NO DATA" in text:
                    return {}
                if "UNABLE" in text:
                    raise NoCar
                return self._matching(command, self._assemble(lines))
            except (NoReply, GarbledReply) as error:
                problem = str(error)
        raise NoReply(f"{command}: {problem}")

    def ask(self, address: Address, command: str) -> bytes | None:
        """Ask one computer. None if it has no answer or refuses; :attr:`refusal` then says why."""
        self._only(address)
        self.refusal = None
        problem = "no reply"
        for _ in range(ATTEMPTS):
            try:
                lines = self.send(command)
                text = " ".join(lines)
                if "NO DATA" in text:
                    return None
                if "UNABLE" in text:
                    raise NoCar
                payload = self._assemble(lines).get(address.reply)
            except (NoReply, GarbledReply) as error:
                problem = str(error)
                continue
            if payload is None:
                return None
            if payload[:1] == bytes([REFUSED]):
                if payload[-1] == WAIT:
                    problem = "it kept asking for more time"
                    self._setting("ATSTFF")
                    continue
                self.refusal = payload[-1]
                return None
            if payload.startswith(_echo(command)):
                return payload
            problem = "an answer to a different question"
        raise NoReply(f"{command}: {problem}")

    def knock(self, request: str) -> list[str]:
        """See whether a computer lives at this address. Returns every address that answered."""
        self._listen_to_all(request)
        try:
            lines = self.send("22F186")  # which session it is in: harmless, and every computer knows
            if "NO DATA" in lines:
                return []
            replies = self._assemble(lines)
        except (NoReply, GarbledReply):
            return []
        return [who for who, said in replies.items() if said[:1] in (b"\x62", bytes([REFUSED]))]

    def _only(self, address: Address) -> None:
        if self._asking == address:
            return
        self._speak_to(address.request)
        # Not every adapter can listen to one address, but `ask` picks out the right reply anyway.
        self._setting(f"ATCRA{address.reply}")
        if self.long_addresses or int(address.reply, 16) == int(address.request, 16) + 8:
            self._setting("ATFCSM0")
        else:  # the adapter can only work out where to say "go on" if the addresses are 8 apart
            for command in (f"ATFCSH{address.request}", "ATFCSD300000", "ATFCSM1"):
                self._setting(command)
        self._asking = address

    def _listen_to_all(self, request: str) -> None:
        listening = isinstance(self._asking, str)
        self._speak_to(request)
        if not listening:
            self._setting("ATCRA18DAF1XX" if self.long_addresses else "ATCRA7XX")
        self._asking = request

    def _speak_to(self, request: str) -> None:
        if self.long_addresses is None:
            raise NotAddressable("Cars this old do not let computers be asked one by one")
        self._asking = None
        if self.long_addresses:
            self._setting("ATCP18")
        if self._setting(f"ATSH{request[-6:]}") is None:
            raise NotAddressable("This adapter cannot ask one computer at a time")

    def _everyone(self) -> None:
        if self._asking is None:
            return
        self._speak_to("18DB33F1" if self.long_addresses else "7DF")
        if self._setting("ATCRA") is None:
            self._setting("ATAR")
        self._setting("ATFCSM0")

    def send(self, command: str, timeout: float = REPLY_TIMEOUT) -> list[str]:
        """Send one command and return the lines of the reply. The only place anything is written."""
        command = check(command)
        self.transport.discard()
        self.transport.write(command.encode("ascii") + b"\r")
        try:
            raw = self.transport.read_until(PROMPT, timeout)
        except TransportTimeout as error:
            self.transcript.append((command, []))
            with contextlib.suppress(TransportTimeout):  # give a slow answer a moment to pass by
                self.transport.read_until(PROMPT, 1.0)
            raise NoReply("no reply in time") from error
        # Some adapters slip NUL bytes in between characters; the datasheet says to ignore them.
        text = raw.replace(b"\0", b"").decode("ascii", "replace").strip("> \r\n")
        text = re.sub(r"SEARCHING\.\.\.|BUS INIT: ?(?:\.\.\.)?(?:OK)?", "\r", text)
        lines = [line.strip() for line in re.split(r"[\r\n]+", text)]
        lines = [line for line in lines if line and line.replace(" ", "").upper() != command]
        self.transcript.append((command, lines))
        return lines

    def _reset(self) -> None:
        for attempt in range(1, ATTEMPTS + 1):
            try:
                self.send("ATZ", RESET_TIMEOUT)
                return
            except NoReply as error:
                if attempt == ATTEMPTS:
                    raise NoReply("The adapter is not answering. Is it plugged in and close by?") from error

    def _setting(self, command: str) -> str | None:
        """The adapter's answer to one of its own commands, or None if it does not know it."""
        answer = " ".join(self.send(command))
        return None if "?" in answer else answer

    @staticmethod
    def _matching(command: str, replies: dict[str, bytes]) -> dict[str, bytes]:
        """Keep real answers, drop refusals, and reject an answer to some other question."""
        expected = _echo(command)
        matching = {}
        for ecu, payload in replies.items():
            if payload[:1] == bytes([REFUSED]):
                continue
            if not payload.startswith(expected):
                raise GarbledReply("an answer to a different question")
            matching[ecu] = payload
        return matching


def _echo(command: str) -> bytes:
    """How a true answer to this command begins."""
    asked = bytes.fromhex(command)
    repeated = {0x19: asked[1:2], 0x22: asked[1:3]}.get(asked[0], asked[1:])
    return bytes([asked[0] + 0x40]) + repeated
