"""What an adapter can really do, whatever it says it is. Low-cost copies often claim more than they can."""

from dataclasses import dataclass, field
from typing import Literal

from dipstick.elm import Adapter, AdapterError, Address

_LONG_QUESTION = "22F187F189F191F195"  # four items at once: nine bytes, two more than one frame holds
_ONE_OF_THEM = "22F187"


@dataclass
class Abilities:
    identity: str = ""
    chip: Literal["ELM327", "STN", "unknown"] = "unknown"
    refused: list[str] = field(default_factory=list)
    long_replies: bool | None = None
    """None means this car gave no chance to find out."""
    long_questions: bool | None = None
    reads_per_second: float | None = None


def examine(adapter: Adapter, engine: Address | None) -> Abilities:
    """Find out by trying, with questions that only read."""
    abilities = Abilities()
    better = " ".join(adapter.send("STI"))
    claimed = " ".join(adapter.send("ATI"))
    if better.startswith("STN"):
        abilities.chip, abilities.identity = "STN", better
    elif "ELM327" in claimed.upper():
        abilities.chip, abilities.identity = "ELM327", claimed
    else:
        abilities.identity = claimed
    abilities.long_replies = _long_replies(adapter)
    if engine:
        abilities.long_questions = _long_questions(adapter, engine)
    return abilities


def _long_replies(adapter: Adapter) -> bool | None:
    try:
        replies = adapter.query("0904")
    except AdapterError:
        return False  # something came, three times, and never whole
    return True if any(len(payload) > 7 for payload in replies.values()) else None


def _long_questions(adapter: Adapter, engine: Address) -> bool | None:
    try:
        if adapter.ask(engine, _ONE_OF_THEM) is None:
            return None  # this computer would not answer either way
        if "?" in " ".join(adapter.send(_LONG_QUESTION)):
            return False
        return True if adapter.ask(engine, _LONG_QUESTION) else None
    except AdapterError:
        return None
