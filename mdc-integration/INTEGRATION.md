# COURS MDC → RoboSpot BaseStation integration

Three files, three paste steps into `C:\xampp\htdocs\Blocks\Blocks-V2\save-page\`.

## 1. Copy the files

```
robospot-export.php   →  C:\xampp\htdocs\Blocks\Blocks-V2\save-page\robospot-export.php
mdc-additions.js      →  C:\xampp\htdocs\Blocks\Blocks-V2\save-page\mdc-additions.js
```

## 2. Add the export button in `mdc.php`

Find this line (top bar, ~line 134):

```html
<a href="/Blocks/Blocks-V2/save-user-projects/User-projects.php" class="action-btn">PROJECTS</a>
```

Add **before** it:

```html
<button class="action-btn success" onclick="robospotExport.openModal()">📡 RoboSpot Export</button>
```

## 3. Add the modal + script at the end of `mdc.php`

Find the closing `</body>` (last lines of the file) and add **before** it:

```html
<!-- ROBOSPOT EXPORT MODAL -->
<div id="robospotModal" style="display:none; position:fixed; inset:0; background:rgba(0,0,0,0.7); z-index:999; align-items:center; justify-content:center;">
    <div style="background:#14161f; border:1px solid #334155; border-radius:12px; padding:18px; width:640px; max-height:85vh; overflow-y:auto;">
        <h3 style="color:#16a34a; margin-bottom:10px;">📡 RoboSpot BaseStation Export</h3>
        <div class="form-row" style="margin-bottom:10px;">
            <div class="form-group" style="flex:2;">
                <label>Show name prefix:</label>
                <input type="text" id="robospotShowName" class="form-control" value="MOB" maxlength="20">
            </div>
            <div class="form-group" style="flex:3;">
                <label>Template (original BaseStation config backup):</label>
                <input type="file" id="robospotTemplate" class="form-control">
            </div>
        </div>
        <div style="font-size:11px; color:#94a3b8; margin-bottom:6px;">
            For each fixture: show block (0-9), fixture slot (0-19), fixture IP.
            Assignments are remembered in this browser.
        </div>
        <div id="robospotFixtureRows" style="display:flex; flex-direction:column; gap:6px; margin-bottom:12px;"></div>
        <style>
            .rs-row { display:grid; grid-template-columns: 1.4fr 1fr 60px 60px 1fr; gap:6px; align-items:center;
                      background:#0f111a; border:1px solid #334155; border-radius:6px; padding:6px 8px; }
            .rs-fxname { font-size:12px; font-weight:bold; color:#f8fafc; overflow:hidden; text-overflow:ellipsis; }
            .rs-pt { font-size:11px; color:#38bdf8; }
            .rs-in, .rs-ip { background:#161821; border:1px solid #334155; color:#fff; padding:4px 6px; border-radius:4px; font-size:11px; width:100%; }
        </style>
        <div class="form-row">
            <button class="action-btn success" onclick="robospotExport.exportBin()">⬇️ Generate .bin for BaseStation</button>
            <button class="action-btn" onclick="robospotExport.downloadJSON()">⬇️ Download JSON only</button>
            <button class="action-btn danger" onclick="robospotExport.closeModal()">Close</button>
        </div>
    </div>
</div>

<script src="mdc-additions.js"></script>
```

## What it does

- **Generate .bin** → posts your fixture assignments (show block, slot, IP, names)
  to `robospot-export.php`, which patches a copy of the template you choose and
  downloads a BaseStation-ready config. Only names/IPs are written; all other
  bytes of the template are preserved (verified safe).
- **Download JSON only** → saves the full MDC state per fixture: block/slot/IP
  assignment plus the live kinematics (pan, tilt, zoom, iris, focus, throw
  distance) and stage position. Use this for archiving or future processing.

## Pan/tilt positions — not written to the .bin (yet)

The RoboSpot config contains three floats per fixture that are *probably*
pan/tilt related (configured fixture: 70.0/632.0/400.0, empty default:
70.0/680.0/398.0) but the exact mapping is not confirmed from one sample. To
enable it:

1. On the BaseStation, export a config unchanged → **config A**
2. Change one fixture's pan (e.g. point it 90° off), export again → **config B**
3. Send both files — the diff will pin the pan/tilt byte offsets and units

Once confirmed, `robospot-export.php` gets one extra write per fixture and the
3D-computed values from MDC flow straight into the BaseStation file.
