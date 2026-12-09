"""Hewalex GECO (RS485) protocol library: pure Python, no Home Assistant imports.

Biblioteka protokołu Hewalex GECO (RS485): czysty Python, bez importów Home Assistant.
"""

from .crc import crc8_dvb_s2, crc16_xmodem
from .frame import (
    FRAME_START,
    STATUS_ERROR,
    STATUS_OK,
    Frame,
    FrameError,
    FrameParser,
    Function,
    build_frame,
    decode_frame,
    parse_frames,
)
from .registers import PCCO_REGISTERS, REGISTERS_BY_ADDRESS, Kind, Register, RegType
from .store import RegisterStore

__all__ = [
    "FRAME_START",
    "PCCO_REGISTERS",
    "REGISTERS_BY_ADDRESS",
    "STATUS_ERROR",
    "STATUS_OK",
    "Frame",
    "FrameError",
    "FrameParser",
    "Function",
    "Kind",
    "RegType",
    "Register",
    "RegisterStore",
    "build_frame",
    "crc8_dvb_s2",
    "crc16_xmodem",
    "decode_frame",
    "parse_frames",
]
