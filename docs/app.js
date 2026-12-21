"use strict";
const D = window.CROP_DATA;

// ---- data: one number per 1 km cell in every layer ----
function unpack(text, type) {
  const bytes = Uint8Array.from(atob(text), c => c.charCodeAt(0));
  return type === "uint8" ? bytes : new Uint16Array(bytes.buffer);
}
const grid = unpack(D.grid, "uint16");  // cell number + 1 of every map pixel, 0 = outside Tigray
for (let i = 1; i < grid.length; i++) grid[i] += grid[i - 1];
const layers = {};
for (const [name, l] of Object.entries(D.layers)) layers[name] = { a: unpack(l.data, l.type), factor: l.factor };
const value = (name, cell) => {
  const l = layers[name], v = l.a[cell];
  return v === 65535 ? null : v / l.factor;
};

// ---- names and colours ----
const PERIODS = { today: "today", ssp245: "2050, medium emissions", ssp585: "2050, high emissions" };
const CLASSES = [["Highly suitable (S1)", "#083f28"], ["Moderately suitable (S2)", "#237a4a"],
  ["Poorly suitable (S3)", "#66b371"], ["Not suitable (N)", "#f2e0cd"]];
const CHANGES = [["Better class than today", "#2166ac"], ["Same class", "#c9ccc6"], ["Worse class than today", "#b2182b"]];
const bins = (limits, unit, labels) => limits.concat(Infinity).map((x, i) =>
  (i === 0 ? `Under ${limits[0]}` : x === Infinity ? `${limits[i - 1]} or more` : `${limits[i - 1]} to ${x}`) + ` ${unit}${labels[i]}`);
const CHILL = bins(D.chillLimits, "hours", [": too little", ": low-chill types", ": medium-chill types", ": high-chill types"])
  .map((t, i) => [t, ["#c3d7ec", "#7ba7d4", "#3a72b0", "#0f3563"][i]]);
const SEASON = bins(D.seasonLimits, "days", [": too short", ": earliest types", ": early types", ": medium types", ": late types"])
  .map((t, i) => [t, ["#e3c9ea", "#b98acb", "#9152ac", "#5f2678", "#2e0b42"][i]]);
const FACTORS = { season: "growing season too short", rain: "rainfall", temp: "temperature", slope: "slope", texture: "soil texture",
  ph: "soil pH", chill: "too little winter chill" };

const NOTES = {
  apple: {
    class_limit: "Too little winter chill is the main limit on almost all farmland. Without enough cold, apple trees can grow but flower and fruit poorly.",
    class_ahp: "Be careful: with 20 % less weight on chill, the suitable area grows almost seven times. The weakest-link map is safer.",
    climate: "Even low-chill apple types need about 250 hours of cold. By 2050 the farmland average falls from 38 hours to 10 or fewer.",
    change: "Most land keeps its class because it is already too warm. The cold highlands that had some chill lose most of it."
  },
  maize: {
    class_limit: "The short rainy season is the main limit, then steep land.",
    class_ahp: "Good rain or soil can hide a season that is too short. Compare with the weakest-link map.",
    climate: "The earliest maize needs about 85 days. Cool highlands need more, because maize ripens slowly there.",
    change_limit: "Little changes, because the growing season stays about as short as today.",
    change_ahp: "The gains in the east come from more rain in the models, but the season there is still only about 50 days."
  }
};

// ---- current choice ----
const form = document.getElementById("controls");
const state = () => Object.fromEntries(new FormData(form));
const CLIMATE = { apple: { layer: "chill", limits: D.chillLimits, legend: CHILL }, maize: { layer: "season", limits: D.seasonLimits, legend: SEASON } };

/** Legend row number of a cell in the chosen map, or -1 for no colour. */
function rowOf(s) {
  const now = layers[`${s.crop}_${s.method}_today`].a;
  if (s.view === "climate") {
    const c = CLIMATE[s.crop], name = `${c.layer}_${s.period}`;
    return cell => {
      const v = value(name, cell);
      return v === null || !now[cell] ? -1 : c.limits.filter(x => v >= x).length;
    };
  }
  const then = layers[`${s.crop}_${s.method}_${s.period}`].a;
  if (s.view === "class") return cell => then[cell] - 1;
  return cell => now[cell] && then[cell] ? 1 + Math.sign(then[cell] - now[cell]) : -1;
}
const legendOf = s => s.view === "climate" ? CLIMATE[s.crop].legend : s.view === "class" ? CLASSES : CHANGES;

// ---- map ----
const map = L.map("map", { zoomControl: false, minZoom: 6, maxZoom: 14 });
L.control.zoom({ position: "topright" }).addTo(map);
L.control.scale({ imperial: false, position: "bottomright" }).addTo(map);
L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",
  { attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors', maxZoom: 19 }).addTo(map);
const corner = (x, y) => L.CRS.EPSG3857.unproject(L.point(x, y));
const bounds = L.latLngBounds(corner(D.west, D.north), corner(D.west + D.width * D.pixel, D.north - D.height * D.pixel));
const canvas = Object.assign(document.createElement("canvas"), { width: D.width, height: D.height });
const strength = document.getElementById("strength");
const overlay = L.imageOverlay("data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==", bounds,
  { className: "cells", opacity: strength.value / 100, alt: "" }).addTo(map);
L.geoJSON(D.border, { style: { color: "#1d2620", weight: 1.6, fill: false }, interactive: false }).addTo(map);
map.fitBounds(bounds);
const hint = L.control({ position: "topleft" });
hint.onAdd = () => Object.assign(L.DomUtil.create("div", "hint"), { textContent: "Click the map for values" });
hint.addTo(map);

function draw() {
  let s = state();
  const change = form.querySelector("[value=change]"), today = form.querySelector("[value=today]");
  if (s.view === "change" && s.period === "today") form.querySelector("[value=ssp245]").checked = true;
  today.disabled = s.view === "change";
  document.getElementById("climate-name").textContent = s.crop === "apple" ? "Winter chill" : "Growing season";
  document.getElementById("methods").hidden = s.view === "climate";
  s = { ...state(), view: s.view };

  const row = rowOf(s), legend = legendOf(s), count = legend.map(() => 0), rows = new Int8Array(D.cells);
  for (let c = 0; c < D.cells; c++) { rows[c] = row(c); if (rows[c] >= 0) count[rows[c]]++; }
  const rgb = legend.map(([, hex]) => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16)));
  const ctx = canvas.getContext("2d"), img = ctx.createImageData(D.width, D.height);
  for (let i = 0; i < grid.length; i++) {
    const r = grid[i] ? rows[grid[i] - 1] : -1;
    if (r >= 0) { img.data.set(rgb[r], 4 * i); img.data[4 * i + 3] = 255; }
  }
  ctx.putImageData(img, 0, 0);
  overlay.setUrl(canvas.toDataURL());

  const crop = s.crop === "apple" ? "Apple" : "Maize", total = count.reduce((a, b) => a + b, 0);
  const what = s.view === "class" ? `${crop} suitability` : s.view === "change" ? `${crop}: change from today`
    : s.crop === "apple" ? "Winter chill, hours" : "Growing season, days";
  document.getElementById("title").textContent = `${what}, ${PERIODS[s.period]}`;
  document.querySelector("#legend tbody").innerHTML = legend.map(([name, colour], i) =>
    `<tr><td><span class="key" style="background:${colour}"></span>${name}</td><td>${count[i].toLocaleString("en")}</td>
     <td>${(100 * count[i] / total).toFixed(1)} %</td></tr>`).join("");
  const n = NOTES[s.crop];
  document.getElementById("note").textContent = n[`${s.view}_${s.method}`] || n[s.view];
}

// ---- click for values ----
function popup(e) {
  const p = L.CRS.EPSG3857.project(e.latlng);
  const x = Math.floor((p.x - D.west) / D.pixel), y = Math.floor((D.north - p.y) / D.pixel);
  const cell = x < 0 || y < 0 || x >= D.width || y >= D.height ? -1 : grid[y * D.width + x] - 1;
  if (cell < 0) return;
  const s = state(), crop = s.crop, show = (v, unit, digits = 0) => v === null ? "no data" : `${v.toLocaleString("en", { maximumFractionDigits: digits })} ${unit}`.trim();
  const cls = period => ["–", "S1", "S2", "S3", "N"][layers[`${crop}_${s.method}_${period}`].a[cell]];
  const farmed = layers[`${crop}_${s.method}_today`].a[cell] > 0, c = CLIMATE[crop];
  const line = (name, f) => `<tr><td>${name}</td>${Object.keys(PERIODS).map(q => `<td>${f(q)}</td>`).join("")}</tr>`;
  const worst = D.factors[crop][layers[`${crop}_worst`].a[cell] - 1];
  L.popup({ maxWidth: 310 }).setLatLng(e.latlng).setContent(
    `<h3>${crop === "apple" ? "Apple" : "Maize"} at ${e.latlng.lat.toFixed(3)}° N, ${e.latlng.lng.toFixed(3)}° E</h3>
     <table><thead><tr><th></th><th>Today</th><th>2050 medium</th><th>2050 high</th></tr></thead><tbody>
     ${farmed ? line("Class", cls) : ""}
     ${line(crop === "apple" ? "Chill, hours" : "Season, days", q => show(value(`${c.layer}_${q}`, cell), ""))}</tbody></table>
     ${farmed ? `<p><b>Weakest point today:</b> ${FACTORS[worst]}</p>` : "<p>Little or no cropland here, so no class is given.</p>"}
     <p>Elevation ${show(value("elevation", cell), "m")}, slope ${show(value("slope", cell), "%", 1)}<br>
     Rain ${show(value(crop === "apple" ? "rain_year" : "rain_season", cell), crop === "apple" ? "mm per year" : "mm, June to September")}<br>
     Soil: ${D.textures[layers.texture.a[cell]] || "no data"}, pH ${show(value("ph", cell), "", 1)}</p>`).openOn(map);
}

form.addEventListener("change", () => { map.closePopup(); draw(); });
strength.addEventListener("input", () => overlay.setOpacity(strength.value / 100));
map.on("click", popup);
draw();
