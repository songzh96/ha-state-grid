"""Unit tests for v0.9.17 optimizations in state_grid."""

from __future__ import annotations

import asyncio
import sys
import time
import types


def test_app_supply_skips_when_cache_is_fresh() -> None:
    """Restarting HA with fresh cached data must not hit State Grid App login."""
    # Stub logger and aiohttp-dependent modules so test runs without HA installed
    pkg = types.ModuleType("custom_components.state_grid")
    pkg.__path__ = ["custom_components/state_grid"]
    sys.modules.setdefault("custom_components", types.ModuleType("custom_components"))
    sys.modules["custom_components.state_grid"] = pkg

    utils_mod = types.ModuleType("custom_components.state_grid.utils")
    logger_mod = types.ModuleType("custom_components.state_grid.utils.logger")

    class _DummyLogger:
        def debug(self, *a, **k): ...
        def info(self, *a, **k): ...
        def warning(self, *a, **k): ...

    logger_mod.LOGGER = _DummyLogger()
    sys.modules["custom_components.state_grid.utils"] = utils_mod
    sys.modules["custom_components.state_grid.utils.logger"] = logger_mod

    app_api_mod = types.ModuleType("custom_components.state_grid.app_api")
    app_api_mod.CHINA = None
    app_api_mod.AppAccount = object
    called = []

    class _FailIfCalledChannel:
        def __init__(self, *a, **k):
            called.append(True)

    app_api_mod.AppChannel = _FailIfCalledChannel
    sys.modules["custom_components.state_grid.app_api"] = app_api_mod

    import importlib
    app_supply = importlib.import_module("custom_components.state_grid.app_supply")
    app_supply._last_fill = 0.0

    class _FreshClient:
        refresh_interval = 12
        powerUserList = [{"consNo_dst": "123456"}]
        timestamp = int(time.time() * 1000) - 60_000  # 1 minute old
        account = "13800138000"
        password = "0" * 32

    res = asyncio.run(app_supply.async_fill_cache(None, _FreshClient()))
    assert res == 0
    assert not called, "AppChannel should NOT be called when cached data is fresh"
