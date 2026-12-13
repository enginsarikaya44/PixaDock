"""Testler için sentetik .lnk (MS-SHLLINK) dosyası üretici."""
import struct


def build_lnk(base=None, suffix="", rel=None, icon=None, icon_index=0, unicode=True, idlist=True, li_unicode=False,
              args=None, work=None, env_target=None):
    flags = ((0x01 if idlist else 0) | (0x02 if base else 0) | (0x08 if rel else 0) | (0x10 if work else 0)
             | (0x20 if args else 0) | (0x40 if icon else 0) | (0x80 if unicode else 0))
    hdr = bytearray(76); struct.pack_into("<I", hdr, 0, 0x4C); struct.pack_into("<I", hdr, 20, flags); struct.pack_into("<i", hdr, 56, icon_index)
    out = bytes(hdr)
    if idlist: out += struct.pack("<H", 2) + b"\x00\x00"
    if base:
        vol = struct.pack("<IIII", 0x11, 3, 0x1234, 0x10) + b"\0"
        hs = 0x24 if li_unicode else 0x1C
        base_off = hs + len(vol); base_b = base.encode("latin-1") + b"\0"; suf_b = suffix.encode("latin-1") + b"\0"
        tail = vol + base_b + suf_b; ub = us = 0
        if li_unicode:
            ub = hs + len(tail); bw = base.encode("utf-16-le") + b"\0\0"; us = ub + len(bw); tail += bw + suffix.encode("utf-16-le") + b"\0\0"
        li = struct.pack("<IIIIIII", hs + len(tail), hs, 1, hs, base_off, 0, base_off + len(base_b))
        if li_unicode: li += struct.pack("<II", ub, us)
        out += li + tail

    def sd(s):
        return struct.pack("<H", len(s)) + (s.encode("utf-16-le") if unicode else s.encode("latin-1"))
    if rel: out += sd(rel)
    if work: out += sd(work)
    if args: out += sd(args)
    if icon: out += sd(icon)
    if env_target:                                  # EnvironmentVariableDataBlock (0xA0000001)
        ansi = env_target.encode("latin-1")[:259].ljust(260, b"\0")
        wide = env_target.encode("utf-16-le")[:518].ljust(520, b"\0")
        out += struct.pack("<II", 0x314, 0xA0000001) + ansi + wide
    return out + struct.pack("<I", 0)                # terminal blok
