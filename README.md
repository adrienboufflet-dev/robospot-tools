# robospot-tools

Tools for reading and generating **Robe RoboSpot BaseStation** configuration
files, reverse-engineered from a real BaseStation config backup
("CONFIG MOBS", 347,377 bytes, BaseStation with 8 configured show slots).

## Contents

- `robospot_config.py` — binary config reader/editor (CLI + importable module)
- `COURS_MDC_integration.md` — JSON interface spec for generating config files
  from external software (e.g. a website)

## Quick start

```bash
# summarize a config backup: shows, fixture IPs, unknown fields
python3 robospot_config.py info "CONFIG MOBS"

# dump every editable field as JSON
python3 robospot_config.py json "CONFIG MOBS" > config.json

# rename show in block 0 (updates current name + name-table slot 1)
python3 robospot_config.py set-name "CONFIG MOBS" 0 "MOB 9 TEST" -o new.bin

# set fixture IP (block 4, fixture slot 1)
python3 robospot_config.py set-ip "CONFIG MOBS" 4 1 10.128.248.99 -o new.bin

# append a copy of block 0 as a new show block
python3 robospot_config.py clone "CONFIG MOBS" 0 --name "NEW SHOW" -o new.bin
```

Safety model: all edits are strictly in-place with length checks; every byte
that is not explicitly edited is preserved, so saving without edits reproduces
the input file byte-for-byte (verified against the original sample).

## Reverse-engineered file format

### Global

```
file := block * N + tail
```

- `N = filesize // 43422` — one block per show slot (8 in the sample)
- block size: **43,422 bytes (0xA99E)**, fixed
- `tail`: 1 byte, `0x1A` (preserved verbatim)

### Block layout (offsets relative to block start)

| Offset | Size | Content |
|---|---|---|
| `0x0000` | 6 | `02 00` + `42 00 00 00` (version 2, chunk length 66) |
| `0x0004` | 20 × 128 | **fixture table** (see below) |
| `0x7BE0` | 32 | current show name, null-padded ASCII |
| `0x7CF4` | 11 | `"default-off"` label — do not edit |
| `0x8024` | 4 | `12 00 00 00` (table marker, 0x12 = 18) |
| `0x802C` | 10 × 16 | **show-name table**, null-padded ASCII; entry 0 mirrors the current show name, then `Show 2` … `Show 10` |
| `0x80CC` | 4 | `13 00 00 00` (table end marker, 0x13 = 19) |
| `0x80D0` | ~10.4 KB | tracking/camera tables (40 slots), color tables, DMX maps |

### Fixture record (128 bytes each, base `0x0004 + 0x80 * slot`)

| Record offset | Type | Meaning |
|---|---|---|
| `+0x04` | f32 | 70.0 when configured |
| `+0x0C` | f32 | 632.0 in sample (pan/tilt related — unconfirmed) |
| `+0x10` | f32 | 400.0 in sample (pan/tilt related — unconfirmed) |
| `+0x18` | u32 | tag `2`, followed by 32-bit value (varies per block) |
| `+0x20` | u32 | tag `3`, followed by 32-bit value |
| `+0x28` | u32 | tag `4` |
| `+0x2E` | u32 | per-fixture property (5/3/4/7 in sample), duplicated at `+0x46` |
| `+0x36` | 16 B | **IPv4 address**, null-padded string |
| `+0x4A..+0x59` | 3 × f32 | secondary float set; empty slots default to 70.0 / 680.0 / 398.0 |

The u32 tags (1, 2, 3, 4, 5, 5, 6) suggest a tagged serialization; tag 6 is
followed by the IP string. Semantics of the numeric fields beyond the IP are
**inferred from a single sample** and marked unconfirmed.

## Caveats

- Decoded from one sample file. Names, IPs, block structure and the editing
  offsets are verified by round-trip and cross-block diffing; float semantics
  and the per-block `prop` value are not.
- Always keep the original backup and test generated files on the BaseStation
  before relying on them.
