"""UDP listener: receives bus traffic from the RS485-to-Ethernet converter.

Odbiornik UDP: odbiera ruch z magistrali przesyłany przez konwerter RS485-Ethernet.

THE LISTENER DOES NOT SEND ON ITS OWN. Only the poller (poller.py), which the user must turn
on, sends requests through ``send()``. ekontrol is normally the bus master and a second master
collides with it (confirmed 2026-12-10).
ODBIORNIK SAM NIC NIE WYSYŁA. Zapytania wysyła tylko moduł odpytywania (poller.py), który musi
włączyć użytkownik, przez ``send()``. Masterem jest zwykle ekontrol, a drugi master z nim koliduje.

The converter (e.g. Waveshare RS485 TO ETH in UDP mode) forwards everything it hears on the
bus to our port. Frames may be glued together or split between datagrams; the stream parser
handles both. Pending bytes are dropped after a pause, because a frame never spans one.
Konwerter (np. Waveshare RS485 TO ETH w trybie UDP) przesyła na nasz port wszystko, co słyszy
na magistrali. Ramki mogą być sklejone albo podzielone między datagramy; parser strumieniowy
obsługuje oba przypadki. Po przerwie oczekujące bajty są odrzucane, bo ramka nigdy jej nie obejmuje.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable

from .frame import Frame, FrameParser
from .stats import BusStats
from .store import RegisterStore

_LOGGER = logging.getLogger(__name__)

DEFAULT_PORT = 4196

# A pause after which unfinished frame bytes are dropped (the longest frame, 80 B, takes ~21 ms)
# Przerwa, po której niedokończona ramka jest odrzucana (najdłuższa ramka, 80 B, trwa ok. 21 ms)
FLUSH_GAP = 0.25

UpdateCallback = Callable[[set[int]], None]
FrameHandler = Callable[[Frame, float], None]


class GecoListener:
    """Receives datagrams, decodes frames and keeps the register store up to date.

    Odbiera datagramy, dekoduje ramki i aktualizuje magazyn rejestrów.

    ``on_update`` is called with the addresses of changed registers, once per datagram that
    changed something. Silence is not reported by a callback: check ``seconds_since_data()``
    from a timer.
    ``on_update`` jest wywoływane z adresami zmienionych rejestrów, raz na datagram, który coś
    zmienił. Cisza nie jest zgłaszana callbackiem: sprawdzaj ``seconds_since_data()`` z timera.
    """

    def __init__(
        self,
        store: RegisterStore | None = None,
        *,
        on_update: UpdateCallback | None = None,
        source_host: str | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.store = store if store is not None else RegisterStore()
        self.stats = BusStats()
        self.on_update = on_update
        self.source_host = source_host or None
        self._clock = clock
        self._parser = FrameParser()
        self._transport: asyncio.DatagramTransport | None = None
        self._closed: asyncio.Future[None] | None = None
        self.last_data_at: float | None = None  # last controller data / ostatnie dane sterownika
        self._frame_handlers: list[FrameHandler] = []
        self.sent_datagrams = 0

    @property
    def running(self) -> bool:
        """True while the socket is open / prawda, dopóki gniazdo jest otwarte."""
        return self._transport is not None

    @property
    def port(self) -> int | None:
        """Bound local port (useful with port 0) / port lokalny (przydatne przy porcie 0)."""
        if self._transport is None:
            return None
        return self._transport.get_extra_info("sockname")[1]

    async def start(self, host: str = "0.0.0.0", port: int = DEFAULT_PORT) -> None:
        """Open the UDP socket; raises OSError if the port is taken.

        Otwiera gniazdo UDP; zgłasza OSError, gdy port jest zajęty.
        """
        if self._transport is not None:
            raise RuntimeError("listener already started / odbiornik już działa")
        loop = asyncio.get_running_loop()
        transport, _ = await loop.create_datagram_endpoint(
            lambda: _GecoProtocol(self), local_addr=(host, port)
        )
        self._transport = transport
        self._closed = loop.create_future()
        _LOGGER.debug("Listening on %s:%s", host, self.port)

    def stop(self) -> None:
        """Start closing the socket; it is closed on the next loop iteration.

        Zaczyna zamykać gniazdo; zamyka się w kolejnym obiegu pętli.
        """
        if self._transport is not None:
            self._transport.close()
            self._transport = None

    async def async_stop(self) -> None:
        """Close the socket and wait until the port is free again.

        Zamyka gniazdo i czeka, aż port będzie znów wolny (ważne przy przeładowaniu).
        """
        closed = self._closed
        self.stop()
        if closed is not None:
            await closed

    def _socket_closed(self) -> None:
        if self._closed is not None and not self._closed.done():
            self._closed.set_result(None)

    def add_frame_handler(self, handler: FrameHandler) -> Callable[[], None]:
        """Call ``handler(frame, now)`` for every valid frame; returns a remover.

        Wywołuje ``handler(frame, now)`` dla każdej poprawnej ramki; zwraca funkcję usuwającą.
        """
        self._frame_handlers.append(handler)
        return lambda: self._frame_handlers.remove(handler)

    def send(self, data: bytes, addr: tuple[str, int]) -> None:
        """Send a datagram to the converter (used only by the poller).

        Wysyła datagram do konwertera (używane tylko przez moduł odpytywania).

        It goes out from the listening socket, so a converter that answers the last sender
        answers us. / Wychodzi z gniazda nasłuchu, więc konwerter odpowiadający ostatniemu
        nadawcy odpowie nam.
        """
        if self._transport is None:
            raise RuntimeError("listener not started / odbiornik nie działa")
        self._transport.sendto(data, addr)
        self.sent_datagrams += 1

    def seconds_since_data(self, now: float | None = None) -> float | None:
        """Seconds since the last controller data, None if none yet.

        Sekundy od ostatnich danych sterownika; None, jeśli jeszcze ich nie było.
        """
        if self.last_data_at is None:
            return None
        return (self._clock() if now is None else now) - self.last_data_at

    def feed(self, data: bytes, addr: tuple[str, int] | None = None) -> set[int]:
        """Process one datagram; return addresses of changed registers.

        Przetwarza jeden datagram; zwraca adresy zmienionych rejestrów.

        Called by the UDP protocol, can also be used directly (tests, replay of files).
        Wywoływane przez protokół UDP; można też używać bezpośrednio (testy, odtwarzanie plików).
        """
        if self.source_host is not None and addr is not None and addr[0] != self.source_host:
            self.stats.ignored_datagrams += 1
            return set()
        now = self._clock()
        stats = self.stats
        previous = stats.last_datagram_at
        if self._parser.pending and previous is not None and now - previous >= FLUSH_GAP:
            self._parser.flush()
        stats.add_datagram(len(data), now)

        changed: set[int] = set()
        for frame in self._parser.feed(data):
            stats.add_frame(frame, now)
            if self.store.accepts(frame):
                self.last_data_at = now
                changed |= self.store.apply(frame, now)
            if _LOGGER.isEnabledFor(logging.DEBUG):
                _LOGGER.debug("Frame: %s", frame.describe())
            for handler in tuple(self._frame_handlers):
                try:
                    handler(frame, now)
                except Exception:
                    _LOGGER.exception("Error in frame handler / błąd w obsłudze ramki")
        stats.junk_bytes = self._parser.junk_bytes
        stats.crc_errors = self._parser.crc_errors

        if changed and self.on_update is not None:
            try:
                self.on_update(changed)
            except Exception:
                _LOGGER.exception("Error in update callback / błąd w callbacku aktualizacji")
        return changed


class _GecoProtocol(asyncio.DatagramProtocol):
    """asyncio glue: passes datagrams to the listener, never sends.

    Klej asyncio: przekazuje datagramy do odbiornika, nigdy nic nie wysyła.
    """

    def __init__(self, listener: GecoListener) -> None:
        self._listener = listener

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        self._listener.feed(data, addr)

    def error_received(self, exc: Exception) -> None:
        _LOGGER.debug("UDP error: %s", exc)

    def connection_lost(self, exc: Exception | None) -> None:
        if exc is not None:
            _LOGGER.warning("UDP socket closed with error: %s", exc)
        self._listener._socket_closed()
