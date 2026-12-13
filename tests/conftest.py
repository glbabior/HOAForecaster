"""Shared pytest set-up – the test-run log (tests/run_log.py), one file per run in .test-runs/."""

from __future__ import annotations

import pytest


def pytest_configure(config: pytest.Config) -> None:
    try:  # the log must never stop the tests running
        from tests.run_log import RunLog

        config.pluginmanager.register(RunLog(), "hoa-run-log")
    except Exception:
        pass
