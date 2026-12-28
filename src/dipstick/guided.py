"""A check-up run from the page, on the connection the live view already has open."""

import threading
import time
from collections.abc import Callable
from datetime import datetime
from typing import Any

from dipstick.cars import Profile
from dipstick.checkup import OFF, RUNNING, Checkup, Driver, run_checkup
from dipstick.elm import Adapter
from dipstick.transports import ConnectionLost

STOPPED = "It was stopped before the end."


class _Stopped(Exception):
    """Someone stopped the check-up, or the whole live view."""


class GuidedCheckup:
    """Started, skipped and stopped from any thread; run by the one thread that talks to the adapter."""

    def __init__(
        self,
        publish: Callable[[dict[str, Any]], None],
        closing: Callable[[], bool],
        *,
        simulated: bool = False,
        save: Callable[[Checkup], None] = lambda checkup: None,
        driver: Driver | None = None,
        hold: float = 1.5,
    ) -> None:
        self._publish = publish
        self._closing = closing
        self._simulated = simulated
        self._save = save
        self._driver = driver
        self._hold = hold
        self._lock = threading.RLock()
        self._checkup: Checkup | None = None
        self._deep = False
        self._skipped = threading.Event()
        self._stopping = threading.Event()
        self._running = False
        self._keep_reading: Callable[[], float | None] = lambda: None
        self.result: dict[str, Any] | None = None

    @property
    def wanted(self) -> bool:
        return self._checkup is not None

    def start(self, profile: Profile | None = None, deep: bool = False) -> bool:
        """False if one is already under way."""
        with self._lock:
            if self._checkup:
                return False
            self._skipped.clear()
            self._stopping.clear()
            self._deep = deep
            taken_at = datetime.now().astimezone().isoformat(timespec="seconds")
            self._checkup = Checkup(taken_at, self._simulated, profile)
            self._show("running", label="Starting")
            return True

    def skip(self) -> None:
        self._skipped.set()

    def stop(self) -> None:
        self._stopping.set()
        with self._lock:
            if self._checkup and not self._running:  # nobody else will notice: the adapter is away
                self._finish(STOPPED)

    def run(self, adapter: Adapter, keep_reading: Callable[[], float | None]) -> None:
        """Do the check-up, or carry on with it. ``keep_reading`` gives the engine speed."""
        with self._lock:
            if not self._checkup:
                return
            self._running = True
            checkup = self._checkup
        self._keep_reading = keep_reading
        try:
            run_checkup(
                adapter,
                person=self,
                deep=self._deep,
                simulated=self._simulated,
                unfinished=checkup,
                on_progress=self._progress,
                wait=self._wait,
            )
        except _Stopped:
            self._finish(STOPPED)
            return
        finally:
            self._running = False
        if checkup.ended_early and not self._stopping.is_set():
            self._show("waiting", label=checkup.ended_early)
            raise ConnectionLost(checkup.ended_early)
        self._finish(checkup.ended_early)

    def ready(self, request: str) -> bool:
        """Wait until the engine does what was asked, or the person skips it."""
        if request == OFF.request:
            return True  # the car is answering already, so its ignition is on
        [phase] = [phase for phase in RUNNING if phase.request == request]
        self._skipped.clear()
        self._show("asking", request=request, rpm=list(phase.rpm), pace=phase.pace)
        if self._driver:
            self._driver.ready(request)
        low, high = phase.rpm
        since: float | None = None
        while not self._skipped.is_set():
            self._check()
            rpm = self._keep_reading()
            if rpm is None or not low <= rpm <= high:
                since = None
                time.sleep(0.01)  # a simulated car answers at once
                continue
            since = since or time.monotonic()
            if time.monotonic() - since >= self._hold:
                self._show("running", label="Taking the readings. Keep the engine as it is.")
                return True
        self._show("running", label="Skipped")
        return False

    def _wait(self, seconds: float) -> None:
        until = time.monotonic() + (0 if self._simulated else seconds)
        while time.monotonic() < until:
            self._check()
            self._keep_reading()

    def _progress(self, done: int, total: int, label: str) -> None:
        self._check()
        self._keep_reading()
        self._show("running", label=label, done=done, total=total)

    def _check(self) -> None:
        if self._stopping.is_set() or self._closing():
            raise _Stopped

    def _show(self, status: str, **more: Any) -> None:
        finished = list(self._checkup.done) if self._checkup else []
        self._publish({"status": status, "finished": finished} | more)

    def _finish(self, ended_early: str | None) -> None:
        with self._lock:
            checkup = self._checkup
            if not checkup:
                return
            checkup.ended_early = ended_early
            self.result = checkup.to_dict()
            self._save(checkup)
            if self._driver:
                self._driver.finished()
            self._show("done", taken_at=checkup.taken_at)
            self._checkup = None
