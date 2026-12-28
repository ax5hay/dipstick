"""What may be sent, in one place.

Every command passes through :func:`check` on its way to the adapter. It is a list of what is
allowed, not of what is forbidden, so a command nobody thought about is refused. Everything here only
reads.
"""

import re

# Services that only report. Left out on purpose: 04 clears fault codes and 08 operates parts of the
# car. Of the services every computer in the car may offer (UDS), only the two that read are here.
_READING = re.compile(
    r"(?:01|06|09)[0-9A-F]{2}"
    r"|02[0-9A-F]{4}"  # what the engine was doing when a fault was stored
    r"|03|07|0A"
    r"|22(?:[0-9A-F]{4}){1,4}"  # up to four items at once
    r"|1902[0-9A-F]{2}"  # fault codes in the given states
    r"|190[46][0-9A-F]{8}"  # what one fault was stored with
)

# Addresses set aside for diagnosis. A header is an address on the car's own network, and most of the
# others are how its computers command each other, so they are never used.
_ADDRESS = r"(?:7[0-9A-F]{2}|DA[0-9A-F]{2}F1|DB33F1)"

# Settings of the adapter itself, all forgotten when it is unplugged or reset, except the protocol
# (ATSP), which some adapters remember. None of these sends anything that alters the car.
_ADAPTER = re.compile(
    r"AT(?:Z|I|@1|RV|IGN|DPN|PPS"  # reset, and questions about the adapter
    r"|E0|L0|S0|H1"  # reply format: no echo, no line feeds, no spaces, show who answered
    r"|AT[012]|ST[0-9A-F]{2}"  # how long to wait for an answer
    r"|SP[0-9A-C]"  # which protocol to speak; 0 is automatic
    rf"|CP18|SH{_ADDRESS}"  # whom to ask
    r"|AR|CRA(?:7[0-9A-FX]{2}|18DAF1[0-9A-FX]{2})?"  # whom to listen to
    rf"|FCSH{_ADDRESS}|FCSD300000|FCSM[01])"  # how to say "go on" during a long answer
    r"|STD?I"  # which chip it is, on the better adapters
)


class ForbiddenCommand(ValueError):
    """The command is not on the reading list, so it was not sent."""


def check(command: str) -> str:
    """Return the command in the form the adapter expects, or refuse it."""
    plain = command.replace(" ", "").upper()
    if _READING.fullmatch(plain) or _ADAPTER.fullmatch(plain):
        return plain
    raise ForbiddenCommand(f"{command!r} is not a read-only command, so it was not sent")
