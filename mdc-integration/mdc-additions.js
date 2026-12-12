/**
 * mdc-additions.js - RoboSpot export for COURS MDC (mdc.php).
 *
 * Add to mdc.php:
 *   1. Button in .top-actions (see INTEGRATION.md)
 *   2. Modal HTML (see INTEGRATION.md)
 *   3. <script src="mdc-additions.js"></script> before </body>
 *
 * Depends on globals defined in mdc.php: `fixtures`, `computeMDCForFixture`.
 */
(function () {
  "use strict";

  const ROBOSPOT_MODELS = {
    FORTE:     { panMax: 540, tiltMax: 265, note: "ROBE FORTE" },
    ESPRITE:   { panMax: 540, tiltMax: 270, note: "ROBE ESPRITE" },
    BMFL_SPOT: { panMax: 540, tiltMax: 270, note: "ROBE BMFL Spot" },
    PAINTE:    { panMax: 540, tiltMax: 210, note: "ROBE PAINTE" }
  };

  function openModal() {
    document.getElementById("robospotModal").style.display = "flex";
    render();
  }

  function closeModal() {
    document.getElementById("robospotModal").style.display = "none";
  }

  function assignment() {
    try { return JSON.parse(localStorage.getItem("robospotAssign") || "{}"); }
    catch (e) { return {}; }
  }

  function saveAssignment(a) {
    localStorage.setItem("robospotAssign", JSON.stringify(a));
  }

  function render() {
    const host = document.getElementById("robospotFixtureRows");
    host.innerHTML = "";
    const assign = assignment();

    fixtures.forEach((fx, i) => {
      const a = assign[fx.id] || { block: 0, slot: i, ip: "" };
      const mdc = computeMDCForFixture(fx);
      const row = document.createElement("div");
      row.className = "rs-row";
      row.innerHTML = `
        <div class="rs-fxname" title="${fx.model}">${fx.name}</div>
        <div class="rs-pt">P:${mdc.panDeg.toFixed(1)}&deg; T:${mdc.tiltDeg.toFixed(1)}&deg;</div>
        <input type="number" class="rs-in" min="0" max="9" step="1" value="${a.block}" data-fx="${fx.id}" data-field="block" title="Show block (0-9)">
        <input type="number" class="rs-in" min="0" max="19" step="1" value="${a.slot}" data-fx="${fx.id}" data-field="slot" title="Fixture slot (0-19)">
        <input type="text" class="rs-ip" value="${a.ip}" data-fx="${fx.id}" data-field="ip" placeholder="10.x.x.x" title="Fixture IP">
      `;
      host.appendChild(row);
    });

    host.oninput = (e) => {
      const t = e.target;
      if (!t.dataset.fx) return;
      const a = assignment();
      a[t.dataset.fx] = a[t.dataset.fx] || {};
      a[t.dataset.fx][t.dataset.field] = t.value;
      saveAssignment(a);
    };
  }

  function buildPayload() {
    const assign = assignment();
    const shows = {};
    fixtures.forEach((fx) => {
      const a = assign[fx.id] || { block: 0, slot: fixtures.indexOf(fx), ip: "" };
      const block = parseInt(a.block, 10) || 0;
      const slot = parseInt(a.slot, 10) || 0;
      const ip = (a.ip || "").trim();
      const mdc = computeMDCForFixture(fx);
      if (!shows[block]) {
        shows[block] = { block, name: document.getElementById("robospotShowName").value + " " + (block + 1), fixtures: [] };
      }
      shows[block].fixtures.push({
        slot,
        ip,
        name: fx.name,
        model: fx.model,
        mdc: {
          panDeg: +mdc.panDeg.toFixed(2),
          tiltDeg: +mdc.tiltDeg.toFixed(2),
          zoomPercent: +mdc.zoomPercent.toFixed(1),
          irisPercent: +mdc.irisPercent.toFixed(1),
          focusPercent: +(mdc.focusPercent || 0).toFixed(1),
          throwDistance: +mdc.throwDistance.toFixed(2)
        },
        position: { x: +(fx.x - 2).toFixed(2), y: +(fx.y - 2).toFixed(2), z: fx.z }
      });
    });
    return {
      output: "robospot-upload.bin",
      generated: new Date().toISOString(),
      note: "pan/tilt values are MDC kinematics; RoboSpot .bin position bytes are NOT written yet (mapping unconfirmed)",
      shows: Object.values(shows)
    };
  }

  function downloadJSON() {
    const payload = buildPayload();
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "robospot-mdc-export.json";
    a.click();
    URL.revokeObjectURL(a.href);
  }

  function exportBin() {
    const input = document.getElementById("robospotTemplate");
    if (!input.files.length) {
      alert("Choose the original BaseStation config backup (e.g. work.bin) as template first.");
      return;
    }
    const form = new FormData();
    form.append("template", input.files[0]);
    form.append("payload", JSON.stringify(buildPayload()));
    fetch("/Blocks/Blocks-V2/save-page/robospot-export.php", { method: "POST", body: form })
      .then((r) => {
        if (!r.ok) return r.text().then((t) => { throw new Error(t); });
        const cd = r.headers.get("Content-Disposition") || "";
        const m = cd.match(/filename="([^"]+)"/);
        return r.blob().then((b) => ({ blob: b, name: m ? m[1] : "robospot-upload.bin" }));
      })
      .then(({ blob, name }) => {
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = name;
        a.click();
        URL.revokeObjectURL(a.href);
      })
      .catch((e) => alert("RoboSpot export failed:\n" + e.message));
  }

  window.robospotExport = { openModal, closeModal, downloadJSON, exportBin };
})();
