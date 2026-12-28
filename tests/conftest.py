from collections.abc import Callable

import pytest

from dipstick.elm import Adapter
from dipstick.simulator import Loopback, Quirks, SimulatedElm


@pytest.fixture
def connect() -> Callable[..., Adapter]:
    """An adapter talking to the simulated car, with whatever quirks a test asks for."""

    def _connect(**quirks: object) -> Adapter:
        return Adapter(Loopback(SimulatedElm(Quirks(**quirks))))

    return _connect
