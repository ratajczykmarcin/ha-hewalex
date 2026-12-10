"""Test setup: loads Home Assistant's test plugin, with workarounds for Windows.

Konfiguracja testów: ładuje wtyczkę testową Home Assistant, z obejściami dla Windows.

Home Assistant does not support Windows, but its test harness works there after three fixes:
Home Assistant nie wspiera Windows, ale jego testy działają tam po trzech poprawkach:

1. ``homeassistant.runner`` and ``homeassistant.util.resource`` import the Unix-only modules
   ``fcntl`` and ``resource``: stub them before the plugin is imported.
   ``homeassistant.runner`` i ``homeassistant.util.resource`` importują moduły tylko z Uniksa
   ``fcntl`` i ``resource``: podstawiamy zaślepki, zanim wtyczka zostanie zaimportowana.
2. The plugin is therefore not auto-loaded (``-p no:homeassistant`` in pyproject.toml) but loaded
   here, after the stubs. Dlatego wtyczka nie ładuje się sama, tylko tutaj, po zaślepkach.
3. The plugin blocks sockets, but the Windows asyncio loop needs a TCP socket pair to start:
   socket blocking is turned off on Windows (it stays on elsewhere).
   Wtyczka blokuje gniazda, a pętla asyncio na Windows potrzebuje do startu pary gniazd TCP:
   na Windows blokada jest wyłączona (gdzie indziej działa).
"""

from __future__ import annotations

import sys
import types

if sys.platform == "win32":
    _fcntl = types.ModuleType("fcntl")
    _fcntl.LOCK_SH, _fcntl.LOCK_EX, _fcntl.LOCK_NB, _fcntl.LOCK_UN = 1, 2, 4, 8
    _fcntl.flock = lambda fd, operation: None
    _fcntl.fcntl = lambda fd, cmd, arg=0: 0
    sys.modules.setdefault("fcntl", _fcntl)

    _resource = types.ModuleType("resource")
    _resource.RLIMIT_NOFILE = 7
    _resource.RLIM_INFINITY = -1
    _resource.getrlimit = lambda resource: (8192, 8192)
    _resource.setrlimit = lambda resource, limits: None
    sys.modules.setdefault("resource", _resource)

    import pytest_socket

    pytest_socket.disable_socket = lambda *args, **kwargs: None

pytest_plugins = ["pytest_homeassistant_custom_component.plugins"]
