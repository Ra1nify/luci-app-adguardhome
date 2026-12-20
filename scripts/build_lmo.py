#!/usr/bin/env python3
"""Convert a .po file to LuCI .lmo format (subset of upstream po2lmo).

Used by the local APK build; the OpenWrt build system compiles the real
po2lmo from luci-base.  Entry keys are hashed with the same canonical
SuperFastHash that lmo.c uses for lookups, so whitespace differences
between the .po text and the runtime string do not matter.
"""
import pathlib
import re
import struct
import sys

MASK = 0xFFFFFFFF


def get16(data, i):
    return data[i] | (data[i + 1] << 8)


def signed_byte(b):
    return b - 256 if b >= 128 else b


def sfh_hash(data, init):
    if not data:
        return 0
    h = init & MASK
    rem = len(data) & 3
    n = len(data) >> 2
    idx = 0
    for _ in range(n):
        h = (h + get16(data, idx)) & MASK
        tmp = ((get16(data, idx + 2) << 11) & MASK) ^ h
        h = ((h << 16) & MASK) ^ tmp
        idx += 4
        h = (h + (h >> 11)) & MASK
    rest = data[idx:]
    if rem == 3:
        h = (h + get16(rest, 0)) & MASK
        h ^= (h << 16) & MASK
        h ^= (signed_byte(rest[2]) << 18) & MASK
        h = (h + (h >> 11)) & MASK
    elif rem == 2:
        h = (h + get16(rest, 0)) & MASK
        h ^= (h << 11) & MASK
        h = (h + (h >> 17)) & MASK
    elif rem == 1:
        h = (h + signed_byte(rest[0])) & MASK
        h ^= (h << 10) & MASK
        h = (h + (h >> 1)) & MASK
    h ^= (h << 3) & MASK
    h = (h + (h >> 5)) & MASK
    h ^= (h << 4) & MASK
    h = (h + (h >> 17)) & MASK
    h ^= (h << 25) & MASK
    h = (h + (h >> 6)) & MASK
    return h & MASK


def canon_hash(data):
    collapsed = re.sub(rb"\s+", b" ", data).strip(b" ")
    return sfh_hash(collapsed, len(collapsed))


def unescape(text):
    out = []
    i = 0
    while i < len(text):
        c = text[i]
        if c == "\\" and i + 1 < len(text):
            n = text[i + 1]
            out.append({'"': '"', "\\": "\\", "n": "\n", "t": "\t", "r": "\r"}.get(n, n))
            i += 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def parse_po_text(text):
    entries = []
    current = None
    field = None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("msgid "):
            if current is not None:
                entries.append(current)
            current = {"id": "", "str": ""}
            field = "id"
            m = re.search(r'"(.*)"\s*$', line)
            if m:
                current["id"] += unescape(m.group(1))
        elif line.startswith("msgstr "):
            field = "str"
            m = re.search(r'"(.*)"\s*$', line)
            if m and current is not None:
                current["str"] += unescape(m.group(1))
        elif line.startswith('"') and current is not None and field:
            m = re.search(r'"(.*)"\s*$', line)
            if m:
                current[field] += unescape(m.group(1))
        elif line == "":
            if current is not None:
                entries.append(current)
                current = None
                field = None
    if current is not None:
        entries.append(current)
    return entries


def parse_po(path):
    return parse_po_text(pathlib.Path(path).read_text(encoding="utf-8"))


def entries_to_lmo(entries):
    body = bytearray()
    index = []
    offset = 0
    for entry in entries:
        key = entry["id"].encode("utf-8")
        val = entry["str"].encode("utf-8")
        if entry["id"] == "" and b"Plural-Forms: " in val:
            val = val.split(b"Plural-Forms: ", 1)[1]
            index.append((0, 0, offset, len(val)))
            body += val
            body += b"\x00" * ((4 - len(val) % 4) % 4)
            offset += len(val) + ((4 - len(val) % 4) % 4)
            continue
        if not key or not val:
            continue
        key_id = canon_hash(key)
        val_id = sfh_hash(val, len(val))
        if key_id == val_id:
            continue
        index.append((key_id, 1, offset, len(val)))
        body += val
        pad = (4 - len(val) % 4) % 4
        body += b"\x00" * pad
        offset += len(val) + pad
    index.sort(key=lambda e: e[0])
    out = bytearray(body)
    for key_id, val_id, off, length in index:
        out += struct.pack(">IIII", key_id, val_id, off, length)
    out += struct.pack(">I", offset)
    return bytes(out), len(index)


def build_lmo(po_path, out_path):
    data, count = entries_to_lmo(parse_po(pathlib.Path(po_path)))
    out_path = pathlib.Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(data)
    return count


if __name__ == "__main__":
    for po, lmo in zip(sys.argv[1::2], sys.argv[2::2]):
        count = build_lmo(po, lmo)
        print(f"{po} -> {lmo}: {count} entries")
