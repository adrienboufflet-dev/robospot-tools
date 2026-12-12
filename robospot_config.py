#!/usr/bin/env python3
"""
robospot_config.py - Robe RoboSpot BaseStation binary config reader/editor.

Reverse-engineered layout (single sample, "CONFIG MOBS", 347,377 bytes):

  file := block * N + tail        N = filesize // 43422 (8 here), tail = 1 byte (0x1A)
  block = 43,422 bytes (0xA99E), one per show slot.

  block-relative offsets:
    0x0004  fixture table: slots of 0x80 (128) bytes, base 4 + 0x80*i
            slot +0x04 f32 (70.0 when set)      slot +0x0c f32 (632.0)
            slot +0x10 f32 (400.0)              slot +0x2e u32 prop (duplicated at +0x46)
            slot +0x36 IPv4 string, null-padded, 16-byte field
            empty slot default floats at +0x4a..+0x59: 70.0, 680.0, 398.0
    0x7be0  current show name, 32-byte null-padded ASCII field
    0x7cf4  "default-off" label (do not edit)
    0x8024  u32 0x12, then show-name table: 10 entries x 16 bytes null-padded
    0x80cc  u32 0x13 (end marker of name table)
    0x80d0  tracking/camera slot tables (40 slots), color tables, DMX maps

  Editing is strictly in-place with length checks; every other byte is
  preserved, so a no-op save round-trips byte-identically.
"""
import argparse
import json
import struct
import sys

STRIDE = 0xA99E
FIX_BASE = 0x04
FIX_STRIDE = 0x80
FIX_COUNT = 20
IP_OFF = 0x36
IP_LEN = 16
PROP_OFFS = (0x2E, 0x46)
NAME_CUR_OFF = 0x7BE0
NAME_CUR_LEN = 32
NAME_TBL_OFF = 0x802C
NAME_TBL_COUNT = 10
NAME_TBL_LEN = 16
F32_SET = (0x04, 0x0C, 0x10)
F32_ALT = (0x4A, 0x4E, 0x52)


def load(path):
    with open(path, "rb") as fh:
        data = fh.read()
    nblocks, extra = divmod(len(data), STRIDE)
    if extra not in (0, 1):
        sys.exit(f"error: size {len(data)} is not a multiple of {STRIDE} (+0/1); not a RoboSpot config?")
    return data, nblocks, data[nblocks * STRIDE:]


def save(path, data):
    with open(path, "wb") as fh:
        fh.write(data)


def block(data, idx):
    return data[idx * STRIDE:(idx + 1) * STRIDE]


def write_block(buf, idx, newblock):
    buf[idx * STRIDE:(idx + 1) * STRIDE] = newblock


def read_fixstring(rec, off, ln):
    return rec[off:off + ln].split(b"\0")[0].decode("ascii", "replace")


def write_fixstring(rec, off, ln, text):
    raw = text.encode("ascii")
    if len(raw) >= ln:
        sys.exit(f"error: '{text}' too long for {ln}-byte field (max {ln - 1})")
    rec[off:off + ln] = raw + b"\0" * (ln - len(raw))


def fixture_info(rec, index):
    ip = read_fixstring(rec, IP_OFF, IP_LEN)
    f32 = lambda o: round(struct.unpack_from("<f", rec, o)[0], 3)
    return {
        "slot": index,
        "ip": ip,
        "prop": struct.unpack_from("<I", rec, PROP_OFFS[0])[0],
        "floats_a": [f32(o) for o in F32_SET],
        "floats_b": [f32(o) for o in F32_ALT],
        "configured": bool(ip),
    }


def show_info(data, nblocks):
    shows = []
    for i in range(nblocks):
        b = block(data, i)
        names = [read_fixstring(b, NAME_TBL_OFF + j * NAME_TBL_LEN, NAME_TBL_LEN)
                 for j in range(NAME_TBL_COUNT)]
        fixtures = [fixture_info(b[FIX_BASE + k * FIX_STRIDE:], k) for k in range(FIX_COUNT)]
        shows.append({
            "block": i,
            "name": read_fixstring(b, NAME_CUR_OFF, NAME_CUR_LEN),
            "name_table": names,
            "fixtures": [f for f in fixtures if f["configured"]],
        })
    return shows


def set_name(data, idx, name):
    b = bytearray(block(data, idx))
    write_fixstring(b, NAME_CUR_OFF, NAME_CUR_LEN, name)
    write_fixstring(b, NAME_TBL_OFF, NAME_TBL_LEN, name)
    write_block(data, idx, b)


def set_ip(data, idx, slot, ip):
    parts = ip.split(".")
    if len(parts) != 4 or not all(p.isdigit() and 0 <= int(p) <= 255 for p in parts):
        sys.exit(f"error: invalid IPv4 address: {ip}")
    b = bytearray(block(data, idx))
    start = FIX_BASE + slot * FIX_STRIDE
    rec = bytearray(b[start:start + FIX_STRIDE])
    write_fixstring(rec, IP_OFF, IP_LEN, ip)
    b[start:start + FIX_STRIDE] = rec
    write_block(data, idx, b)


def cmd_info(a):
    data, nblocks, tail = load(a.file)
    print(f"{a.file}: {len(data)} bytes, {nblocks} show block(s), trailing {len(tail)} byte(s)")
    for s in show_info(data, nblocks):
        fix = ", ".join(f"[{f['slot']}] {f['ip'] or '-'} (prop={f['prop']})" for f in s["fixtures"]) or "-"
        print(f"  block {s['block']}: '{s['name']}'  fixtures: {fix}")


def cmd_json(a):
    data, nblocks, _ = load(a.file)
    print(json.dumps(show_info(data, nblocks), indent=2))


def cmd_set_name(a):
    data, nblocks, _ = load(a.file)
    if not 0 <= a.block < nblocks:
        sys.exit(f"error: block must be 0..{nblocks - 1}")
    set_name(data, a.block, a.name)
    save(a.out, bytes(data))
    print(f"block {a.block} name -> '{a.name}' (current + table slot 1) written to {a.out}")


def cmd_set_ip(a):
    data, nblocks, _ = load(a.file)
    if not 0 <= a.block < nblocks:
        sys.exit(f"error: block must be 0..{nblocks - 1}")
    if not 0 <= a.slot < FIX_COUNT:
        sys.exit(f"error: fixture slot must be 0..{FIX_COUNT - 1}")
    set_ip(data, a.block, a.slot, a.ip)
    save(a.out, bytes(data))
    print(f"block {a.block} fixture {a.slot} ip -> {a.ip} written to {a.out}")


def cmd_clone(a):
    data, nblocks, tail = load(a.file)
    if not 0 <= a.src < nblocks:
        sys.exit(f"error: source block must be 0..{nblocks - 1}")
    newblock = block(data, a.src)
    dst = data[:nblocks * STRIDE] + newblock + tail
    if a.name:
        set_name(dst, nblocks, a.name)
    save(a.out, bytes(dst))
    print(f"block {a.src} cloned as block {nblocks} -> {a.out}"
          + (f" named '{a.name}'" if a.name else " (same name; rename advised)"))


def main():
    p = argparse.ArgumentParser(description="RoboSpot BaseStation config tool")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("info", help="summarize blocks/shows/fixtures")
    sp.add_argument("file")
    sp.set_defaults(fn=cmd_info)

    sp = sub.add_parser("json", help="dump editable fields as JSON")
    sp.add_argument("file")
    sp.set_defaults(fn=cmd_json)

    sp = sub.add_parser("set-name", help="set show name of a block")
    sp.add_argument("file"); sp.add_argument("block", type=int); sp.add_argument("name")
    sp.add_argument("-o", "--out", default=None)
    sp.set_defaults(fn=cmd_set_name)

    sp = sub.add_parser("set-ip", help="set fixture IP in a block")
    sp.add_argument("file"); sp.add_argument("block", type=int)
    sp.add_argument("slot", type=int); sp.add_argument("ip")
    sp.add_argument("-o", "--out", default=None)
    sp.set_defaults(fn=cmd_set_ip)

    sp = sub.add_parser("clone", help="append a copy of a block as a new block")
    sp.add_argument("file"); sp.add_argument("src", type=int)
    sp.add_argument("--name", default=None)
    sp.add_argument("-o", "--out", default=None)
    sp.set_defaults(fn=cmd_clone)

    args = p.parse_args()
    if getattr(args, "out", None) is None and args.cmd in ("set-name", "set-ip", "clone"):
        args.out = args.file
    args.fn(args)


if __name__ == "__main__":
    main()
