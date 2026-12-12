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

DEFAULT_PORT: Final = 4196
DEFAULT_TIMEOUT: Final = 5  # minutes / minuty

# The config flow waits for the serial number (block 100), which ekontrol reads every ~57 s
# Config flow czeka na numer seryjny (blok 100), który ekontrol czyta co ok. 57 s
WAIT_FOR_DATA_SECONDS: Final = 90

# How often silence on the bus is checked / jak często sprawdzana jest cisza na magistrali
SILENCE_CHECK_INTERVAL: Final = timedelta(seconds=10)

# Controller identity registers / rejestry identyfikacji sterownika
REG_SOFTWARE_VERSION: Final = 102
REG_HARDWARE_VERSION: Final = 104
REG_SERIAL_NUMBER: Final = 106  # U32: 106-109
