"""Constants of the Hewalex integration / stałe integracji Hewalex."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "hewalex"
MANUFACTURER: Final = "Hewalex"
MODEL: Final = "PCCO"

# Config entry keys / klucze wpisu konfiguracji
CONF_SOURCE_HOST: Final = "source_host"  # optional converter IP filter / opcjonalny filtr IP
CONF_TIMEOUT: Final = "timeout"  # minutes without data -> unavailable / minuty bez danych
CONF_T15_CONTACT: Final = "t15_contact"  # input T15 is a contact / wejście T15 to styk
# Active polling (off by default) / aktywne odpytywanie (domyślnie wyłączone)
CONF_POLLING: Final = "polling"
CONF_CONVERTER_HOST: Final = "converter_host"
CONF_CONVERTER_PORT: Final = "converter_port"
CONF_POLL_INTERVAL: Final = "poll_interval"  # seconds / sekundy
CONF_POLL_PHYS: Final = "poll_phys"  # our physical address / nasz adres fizyczny
CONF_POLL_LOG: Final = "poll_log"  # our logical address / nasz adres logiczny
POLLING_OFF: Final = "off"  # listen only / tylko nasłuch
POLLING_WITH_EKONTROL: Final = "with_ekontrol"  # extra requests next to ekontrol
# The integration is the only master (no ekontrol); NOT tested on a real device yet
# Integracja jest jedynym masterem (bez ekontrol); jeszcze NIE testowane na prawdziwym urządzeniu
POLLING_WITHOUT_EKONTROL: Final = "without_ekontrol"
POLLING_MODES: Final = (POLLING_OFF, POLLING_WITH_EKONTROL, POLLING_WITHOUT_EKONTROL)
# Writing settings (off by default; user's decision 2026-12-24): the settings become number
# entities and writes go to the converter set for polling, in ekontrol's quiet windows
# Zapis nastaw (domyślnie wyłączony; decyzja użytkownika 2026-12-24): nastawy stają się encjami
# number, a zapisy idą do konwertera ustawionego dla odpytywania, w oknach ciszy ekontrol
CONF_WRITE_SETTINGS: Final = "write_settings"
# Longest wait for one write: right after a start, learning ekontrol takes up to ~70 s
# Najdłuższe czekanie na jeden zapis: tuż po starcie nauka ekontrol trwa do ok. 70 s
WRITE_TIMEOUT: Final = 90

DEFAULT_PORT: Final = 4196
DEFAULT_TIMEOUT: Final = 5  # minutes / minuty
# Input T15 is wired to the flow switch S15 by default (user's decision 2026-12-14)
# Wejście T15 domyślnie podłączone do czujnika przepływu S15 (decyzja użytkownika 2026-12-14)
DEFAULT_T15_CONTACT: Final = True
DEFAULT_CONVERTER_PORT: Final = 4196  # converter's Device Port / port konwertera
DEFAULT_POLL_INTERVAL: Final = 20  # like the old Node-RED flow / jak dawny Node-RED
MIN_POLL_INTERVAL: Final = 20  # user's decision 2026-12-14 / decyzja użytkownika 2026-12-14
# Our master address: one past Node-RED's 3/3 (physical 4 is the controller)
# Nasz adres mastera: numer dalej niż Node-RED 3/3 (fizyczny 4 to sterownik)
DEFAULT_POLL_PHYS: Final = 5
DEFAULT_POLL_LOG: Final = 4
RESERVED_PHYS: Final = frozenset({1, 4})  # ekontrol, controller / ekontrol, sterownik

# The config flow waits for the serial number (block 100), which ekontrol reads every ~57 s
# Config flow czeka na numer seryjny (blok 100), który ekontrol czyta co ok. 57 s
WAIT_FOR_DATA_SECONDS: Final = 90
# Without ekontrol the config flow first listens whether ekontrol is there after all (it polls
# every ~3 s), and only then asks the controller for the serial number itself
# Bez ekontrol config flow najpierw słucha, czy ekontrol jednak jest (pyta co ok. 3 s), i dopiero
# potem sam pyta sterownik o numer seryjny
EKONTROL_CHECK_SECONDS: Final = 10
SERIAL_QUERY_ATTEMPTS: Final = 3

# How often silence on the bus is checked / jak często sprawdzana jest cisza na magistrali
SILENCE_CHECK_INTERVAL: Final = timedelta(seconds=10)

# Controller identity registers / rejestry identyfikacji sterownika
REG_SOFTWARE_VERSION: Final = 102
REG_HARDWARE_VERSION: Final = 104
REG_SERIAL_NUMBER: Final = 106  # U32: 106-109
