# COURS MDC → RoboSpot BaseStation integration

Goal: let the COURS MDC page on your website generate a valid RoboSpot
BaseStation config file for upload.

## Strategy: template + patch (not from-scratch generation)

The binary format contains thousands of bytes of tables (tracking slots,
colors, DMX maps) whose semantics are not fully mapped yet. Generating a file
from scratch is therefore risky. Instead:

1. Keep one known-good BaseStation config as your **template** (your current
   "CONFIG MOBS" backup).
2. Your website produces a small JSON description of what changed
   (names, fixture IPs).
3. `robospot_config.py` applies that JSON to the template and writes the
   final file. Everything unedited is byte-preserved, so the result loads
   exactly like the template did.

## JSON interface

```json
{
  "template": "CONFIG MOBS",
  "output": "robospot_upload.bin",
  "shows": [
    { "block": 0, "name": "MOB 1 JUL", "fixtures": [ { "slot": 0, "ip": "10.126.218.28" } ] },
    { "block": 1, "name": "MOB 2 JUL", "fixtures": [ { "slot": 0, "ip": "10.126.218.29" } ] }
  ]
}
```

Constraints enforced by the tool:

- show names: ASCII, max 31 chars for the current-name field, 15 chars for
  the name-table entries (both are written on `set-name`)
- fixture IPs: dotted quad, max 15 chars
- fixture slots: 0–19; blocks: 0..(number of blocks in template − 1)

## Example generator (Python)

```python
import json, subprocess, sys

def build_robospot_config(spec_path):
    spec = json.load(open(spec_path))
    data = spec["template"]
    for show in spec["shows"]:
        if "name" in show:
            subprocess.run([sys.executable, "robospot_config.py", "set-name",
                            data, str(show["block"]), show["name"],
                            "-o", data], check=True)
        for fx in show.get("fixtures", []):
            subprocess.run([sys.executable, "robospot_config.py", "set-ip",
                            data, str(show["block"]), str(fx["slot"]), fx["ip"],
                            "-o", data], check=True)
    return spec["output"]
```

Or import the module directly (no subprocess):

```python
import importlib.util
spec = importlib.util.spec_from_file_location("rs", "robospot_config.py")
rs = importlib.util.module_from_spec(spec); spec.loader.exec_module(rs)

data, nblocks, tail = rs.load("CONFIG MOBS")
rs.set_name(data, 0, "MOB 1 JUL")
rs.set_ip(data, 0, 0, "10.126.218.28")
rs.save("robospot_upload.bin", bytes(data))
```

A PHP website can shell out to the CLI the same way, or generate the JSON and
call a tiny Python worker.

## Upload path

RoboSpot BaseStation restores a config from its own backup mechanism
(USB/export via the BaseStation UI). Produce the file with the tool, copy it
onto the medium the BaseStation expects (same file name/extension as the
original backup), and restore it from the UI.

## Verifying a generated file before upload

```bash
# must print exactly the names/IPs you set
python3 robospot_config.py info robospot_upload.bin

# unchanged fields only -> safe
diff <(xxd original_backup) <(xxd robospot_upload.bin) | wc -l
```

Only the edited name/IP byte ranges should differ.
