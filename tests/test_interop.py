"""Against an ELM327 simulator written by someone else (Ircama's ELM327-emulator), over TCP."""

import importlib.util
import socket
import subprocess
import sys
import time

import pytest

from dipstick.elm import Adapter
from dipstick.scan import run_scan
from dipstick.transports import SerialTransport

pytestmark = [
    pytest.mark.interop,
    pytest.mark.skipif(importlib.util.find_spec("elm") is None, reason="uv sync --group interop"),
]


@pytest.fixture
def emulator(tmp_path):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    process = subprocess.Popen(
        [
            sys.executable,
            "-W",
            "ignore",
            "-m",
            "elm",
            "-s",
            "car",
            "-n",
            str(port),
            "-b",
            str(tmp_path / "log"),
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        cwd=tmp_path,
    )
    yield f"socket://127.0.0.1:{port}"
    process.terminate()
    process.wait(timeout=10)
    process.stdin.close()


def test_a_whole_scan_of_someone_elses_car(emulator):
    for attempt in range(50):
        try:
            transport = SerialTransport(emulator)
            break
        except Exception:
            if attempt == 49:
                raise
            time.sleep(0.2)
    try:
        scan = run_scan(Adapter(transport), include_vin=True)
    finally:
        transport.close()
    names = {r.name for ecu in scan.ecus.values() for r in ecu.readings}
    assert scan.ended_early is None
    assert scan.adapter.protocol == "CAN, 11-bit, 500 kbit/s"
    assert {"Engine speed", "Coolant temperature", "Road speed"} <= names
    assert len(scan.vin) == 17
