# -*- coding: utf-8 -*-
"""Reescribe el recurso RT_VERSION del exe con VS_VERSIONINFO completo (incluye ProductDescription)."""
import struct
import sys

import win32api
import win32con

EXE = sys.argv[1] if len(sys.argv) > 1 else "CompresorVideo.exe"


def u16z(s: str) -> bytes:
    return s.encode("utf-16-le") + b"\x00\x00"


def pad4(b: bytes) -> bytes:
    return b + b"\x00" * ((4 - (len(b) % 4)) % 4)


def make_string(key: str, value: str) -> bytes:
    k = u16z(key)
    v = u16z(value)
    body = struct.pack("<HHH", 0, len(v) // 2, 1) + k
    body = pad4(body)
    body += v
    body = pad4(body)
    return struct.pack("<H", len(body)) + body[2:]


def make_block(key: str, children: list, value: bytes = b"", value_len: int = 0, vtype: int = 1) -> bytes:
    body = struct.pack("<HHH", 0, value_len, vtype) + u16z(key)
    body = pad4(body)
    if value:
        body += value
    for ch in children:
        body += ch
    body = pad4(body)
    return struct.pack("<H", len(body)) + body[2:]


def fixed_file_info() -> bytes:
    # VS_FIXEDFILEINFO: 13 DWORDs, version 1.0.0.0
    return struct.pack(
        "<13I",
        0xFEEF04BD,  # dwSignature
        0x00010000,  # dwStrucVersion
        0x00010000,  # dwFileVersionMS
        0x00000000,  # dwFileVersionLS
        0x00010000,  # dwProductVersionMS
        0x00000000,  # dwProductVersionLS
        0x0000003F,  # dwFileFlagsMask
        0x00000000,  # dwFileFlags
        0x00040004,  # dwFileOS = VOS_NT_WINDOWS32
        0x00000001,  # dwFileType = VFT_APP
        0x00000000,  # dwFileSubtype
        0x00000000,  # dwFileDateMS
        0x00000000,  # dwFileDateLS
    )


# VarFileInfo original (Translation 040904b0), bloque de 68 bytes reutilizable
VAR_FILE_INFO = bytes.fromhex(
    "440000000100560061007200460069006c00650049006e0066006f0000000000"
    "2400040000005400720061006e0073006c006100740069006f006e00000000000000b004"
)


def build_version_info(strings: dict) -> bytes:
    entries = [make_string(k, v) for k, v in strings.items()]
    string_table = make_block("040904b0", entries)
    string_file_info = make_block("StringFileInfo", [string_table])
    root = make_block(
        "VS_VERSION_INFO",
        [VAR_FILE_INFO, string_file_info],
        value=fixed_file_info(),
        value_len=52,
        vtype=0,
    )
    return root


STRINGS = {
    "CompanyName": "Gerardo.Castro.Mtz",
    "FileDescription": "Compresor de Video a MP4",
    "FileVersion": "1.0.0.0",
    "InternalName": "CompresorVideo.exe",
    "LegalCopyright": "Copyright (c) Gerardo.Castro.Mtz",
    "LegalTrademarks": "",
    "OriginalFilename": "CompresorVideo.exe",
    "ProductName": "Compresor de Video a MP4",
    "ProductVersion": "1.0.0.0",
    "ProductDescription": "Comprime videos a MP4 con ffmpeg: H.264, HEVC, AV1, NVENC, drag-and-drop.",
}


def main():
    blob = build_version_info(STRINGS)
    h = win32api.BeginUpdateResource(EXE, False)
    try:
        win32api.UpdateResource(h, win32con.RT_VERSION, 1, blob)
    finally:
        win32api.EndUpdateResource(h, False)
    print(f"Version info escrita en {EXE} ({len(blob)} bytes)")


if __name__ == "__main__":
    main()
