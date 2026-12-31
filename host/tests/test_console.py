import os
import sys
from types import SimpleNamespace

import pytest

from libretag.console import open_serial


class FakeSerial:
    def __init__(self):
        object.__setattr__(self, "log", [])

    def __setattr__(self, name, value):
        if name in ("dtr", "rts"):
            self.log.append((name, value))
        object.__setattr__(self, name, value)

    def open(self):
        self.log.append("open")


@pytest.fixture(autouse=True)
def fake_serial(monkeypatch):
    monkeypatch.setitem(sys.modules, "serial", SimpleNamespace(Serial=FakeSerial))


@pytest.mark.skipif(os.name != "posix", reason="POSIX open sequence")
def test_esp_releases_rts_before_dtr():
    log = open_serial("/dev/fake", esp=True).log
    assert log == [("dtr", True), ("rts", True), "open", ("rts", False), ("dtr", False)]


def test_nrf_opens_with_dtr_up():
    assert open_serial("/dev/fake").log == [("dtr", True), ("rts", False), "open"]
