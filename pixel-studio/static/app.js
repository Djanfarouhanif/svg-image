"use strict";
const $ = (s) => document.querySelector(s);
const stage = $("#stage"), world = $("#world"), frame = $("#frame"), img = $("#img");
const cursorPx = $("#cursorPx"), pinPx = $("#pinPx"), pxgrid = $("#pxgrid");

const st = { versions: [], cur: null, z: 1, tx: 0, ty: 0, w: 0, h: 0, data: null, nom: "image" };

/* ---------- utilitaires ---------- */
const fmtInt = (n) => n.toLocaleString("fr-FR").replace(/\u202f|\u00a0/g, " ");
const num = (v) => String(Math.round(v * 1e6) / 1e6);
const hex2 = (n) => Math.max(0, Math.min(255, Math.round(n))).toString(16).padStart(2, "0");

let toastTimer;
function toast(msg, err = false) {
  const el = $("#toast");
  el.textContent = msg; el.className = "toast" + (err ? " err" : ""); el.hidden = false;
  clearTimeout(toastTimer); toastTimer = setTimeout(() => (el.hidden = true), err ? 5000 : 2500);
}
function busy(texte) {
  $("#busyText").textContent = texte || "Traitement…"; $("#busy").hidden = !texte;
}
async function api(path, opts) {
  const res = await fetch(path, opts);
  if (!res.ok) {
    let msg = res.statusText;
    try { msg = (await res.json()).erreur || msg; } catch (_) {}
    throw new Error(msg);
  }
  return res;
}
function telecharger(blob, nom) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob); a.download = nom; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}

/* ---------- vue : zoom / déplacement ---------- */
function applyView() {
  world.style.transform = `translate(${st.tx}px, ${st.ty}px) scale(${st.z})`;
  world.style.setProperty("--z", st.z);
  // petits carrés du fond : suivent le zoom et le déplacement
  let s = 24 * st.z;
  while (s < 14) s *= 2;
  while (s > 56) s /= 2;
  stage.style.backgroundSize = `${s}px ${s}px`;
  stage.style.backgroundPosition = `${st.tx}px ${st.ty}px`;
  // grille de pixels visible quand on zoome beaucoup
  const grille = st.z >= 8;
  pxgrid.style.display = grille ? "block" : "none";
  pxgrid.style.setProperty("--t", `${1 / st.z}px`);
  $("#zoomLabel").textContent = `${Math.round(st.z * 100)}%`;
}
function zoomAt(factor, cx, cy) {
  const z = Math.min(128, Math.max(0.02, st.z * factor));
  const k = z / st.z;
  st.tx = cx - (cx - st.tx) * k; st.ty = cy - (cy - st.ty) * k; st.z = z;
  applyView();
}
function fit() {
  if (!st.w) return;
  const r = stage.getBoundingClientRect();
  const z = Math.min((r.width - 80) / st.w, (r.height - 80) / st.h, 8);
  st.z = Math.max(z, 0.02);
  st.tx = (r.width - st.w * st.z) / 2; st.ty = (r.height - st.h * st.z) / 2;
  applyView();
}
function actual() {
  if (!st.w) return;
  const r = stage.getBoundingClientRect();
  st.z = 1; st.tx = (r.width - st.w) / 2; st.ty = (r.height - st.h) / 2; applyView();
}
$("#zoomIn").onclick = () => { const r = stage.getBoundingClientRect(); zoomAt(1.5, r.width / 2, r.height / 2); };
$("#zoomOut").onclick = () => { const r = stage.getBoundingClientRect(); zoomAt(1 / 1.5, r.width / 2, r.height / 2); };
$("#zoomFit").onclick = fit;
$("#zoom100").onclick = actual;
window.addEventListener("resize", () => st.w && applyView());

stage.addEventListener("wheel", (e) => {
  if (!st.w) return;
  e.preventDefault();
  const r = stage.getBoundingClientRect();
  zoomAt(Math.exp(-e.deltaY * 0.0015), e.clientX - r.left, e.clientY - r.top);
}, { passive: false });

/* ---------- pixel sous la souris ---------- */
function pixelAt(e) {
  const r = stage.getBoundingClientRect();
  const x = Math.floor((e.clientX - r.left - st.tx) / st.z);
  const y = Math.floor((e.clientY - r.top - st.ty) / st.z);
  return x >= 0 && y >= 0 && x < st.w && y < st.h ? { x, y } : null;
}
function placeBox(el, p) {
  el.style.left = p.x + "px"; el.style.top = p.y + "px"; el.hidden = false;
}
function showPixel(p) {
  if (!p || !st.data) {
    $("#pxPos").textContent = "Survolez l'image"; $("#pxRgba").textContent = "—"; $("#pxHex").textContent = "";
    $("#swatch").innerHTML = ""; return;
  }
  const i = (p.y * st.w + p.x) * 4, d = st.data.data;
  const [r, g, b, a] = [d[i], d[i + 1], d[i + 2], d[i + 3]];
  $("#pxPos").textContent = `x = ${p.x}   y = ${p.y}`;
  $("#pxRgba").textContent = `(${r}, ${g}, ${b}, ${a})`;
  $("#pxHex").textContent = `#${hex2(r)}${hex2(g)}${hex2(b)}${a < 255 ? hex2(a) : ""}`;
  $("#swatch").innerHTML = `<i style="background:rgba(${r},${g},${b},${a / 255})"></i>`;
}

let drag = null;
stage.addEventListener("pointerdown", (e) => {
  if (e.button !== 0) return;
  if (!st.w) { $("#fileInput").click(); return; }
  drag = { x: e.clientX, y: e.clientY, tx: st.tx, ty: st.ty, moved: false };
  stage.setPointerCapture(e.pointerId);
});
stage.addEventListener("pointermove", (e) => {
  if (!st.w) return;
  if (drag) {
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    if (!drag.moved && Math.hypot(dx, dy) > 3) { drag.moved = true; stage.classList.add("dragging"); }
    if (drag.moved) { st.tx = drag.tx + dx; st.ty = drag.ty + dy; applyView(); return; }
  }
  const p = pixelAt(e);
  if (p) { placeBox(cursorPx, p); } else { cursorPx.hidden = true; }
  showPixel(p);
});
stage.addEventListener("pointerup", async (e) => {
  const was = drag; drag = null; stage.classList.remove("dragging");
  if (!was || was.moved) return;
  const p = pixelAt(e);
  if (!p) { pinPx.hidden = true; $("#pxExact").hidden = true; return; }
  placeBox(pinPx, p);
  try {
    const d = await (await api(`/api/pixel/${st.cur}?x=${p.x}&y=${p.y}`)).json();
    const ex = $("#pxExact");
    ex.hidden = false;
    ex.textContent = `Pixel épinglé (${p.x}, ${p.y})\nvaleur exacte : (${num(d.r)}, ${num(d.g)}, ${num(d.b)}, ${num(d.a)})`;
    ex.style.whiteSpace = "pre-line";
  } catch (err) { toast(err.message, true); }
});
stage.addEventListener("pointerleave", () => { if (!drag) { cursorPx.hidden = true; showPixel(null); } });

/* ---------- chargement / versions ---------- */
async function afficherVersion(id) {
  const v = st.versions.find((x) => x.id === id);
  if (!v) return;
  st.cur = id; st.nom = v.nom;
  await new Promise((ok, ko) => {
    img.onload = ok; img.onerror = () => ko(new Error("Impossible d'afficher l'image"));
    img.src = `/api/png/${id}`;
  });
  const first = st.w !== v.largeur || st.h !== v.hauteur;
  st.w = v.largeur; st.h = v.hauteur;
  frame.style.width = st.w + "px"; frame.style.height = st.h + "px";
  img.width = st.w; img.height = st.h;
  const c = document.createElement("canvas"); c.width = st.w; c.height = st.h;
  const ctx = c.getContext("2d", { willReadFrequently: true });
  ctx.drawImage(img, 0, 0);
  st.data = ctx.getImageData(0, 0, st.w, st.h);

  world.hidden = false; stage.classList.remove("empty"); $("#hint").hidden = false;
  pinPx.hidden = true; cursorPx.hidden = true; $("#pxExact").hidden = true; showPixel(null);
  $("#fileName").textContent = `${v.nom} — ${v.label}`;
  $("#infoDim").textContent = `${st.w} × ${st.h}`;
  $("#infoPx").textContent = fmtInt(v.pixels);
  rendreVersions();
  if (first) fit(); else applyView();
}
function rendreVersions() {
  const box = $("#versions");
  box.innerHTML = "";
  st.versions.forEach((v) => {
    const b = document.createElement("button");
    b.textContent = v.label; b.title = "Revenir à cette version";
    if (v.id === st.cur) b.className = "on";
    b.onclick = () => afficherVersion(v.id).catch((e) => toast(e.message, true));
    box.appendChild(b);
  });
}
async function importer(file) {
  if (!file) return;
  busy("Chargement…");
  try {
    const fd = new FormData(); fd.append("fichier", file);
    const v = await (await api("/api/upload", { method: "POST", body: fd })).json();
    st.versions = [v]; st.w = 0;
    await afficherVersion(v.id);
  } catch (e) { toast(e.message, true); } finally { busy(null); }
}
$("#openBtn").onclick = () => $("#fileInput").click();
$("#fileInput").onchange = (e) => { importer(e.target.files[0]); e.target.value = ""; };
stage.classList.add("empty");
["dragenter", "dragover"].forEach((t) => stage.addEventListener(t, (e) => { e.preventDefault(); stage.classList.add("over"); }));
["dragleave", "drop"].forEach((t) => stage.addEventListener(t, (e) => { e.preventDefault(); stage.classList.remove("over"); }));
stage.addEventListener("drop", (e) => importer(e.dataTransfer.files[0]));

/* ---------- ajouter une valeur ---------- */
async function appliquer(signe) {
  if (!st.cur) return toast("Importez d'abord une image", true);
  const val = (id) => parseFloat($(id).value) || 0;
  busy("Calcul…");
  try {
    const v = await (await api("/api/ajouter", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        id: st.cur, r: signe * val("#addR"), g: signe * val("#addG"), b: signe * val("#addB"),
        plafond: $("#plafond").checked,
      }),
    })).json();
    st.versions.push(v);
    await afficherVersion(v.id);
  } catch (e) { toast(e.message, true); } finally { busy(null); }
}
$("#applyAdd").onclick = () => appliquer(1);
$("#applySub").onclick = () => appliquer(-1);
document.querySelectorAll("[data-add]").forEach((b) => {
  b.onclick = () => {
    const [r, g, bl] = b.dataset.add.split(",");
    $("#addR").value = r; $("#addG").value = g; $("#addB").value = bl;
    $("#plafond").checked = !r.includes(".") && !g.includes(".") && !bl.includes(".");
  };
});

/* ---------- exports ---------- */
let modalBlob = null, modalName = "";
async function exporter(kind, options, texte) {
  if (!st.cur) return toast("Importez d'abord une image", true);
  busy(texte || "Export…");
  try {
    const zip = $("#zip").checked;
    const res = await api(`/api/export/${kind}`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: st.cur, zip, options: options || {} }),
    });
    const blob = await res.blob();
    const nom = res.headers.get("X-Filename") || `export.${kind}`;
    if (!zip && nom.endsWith(".svg")) {
      ouvrirApercu(blob, nom);
    } else {
      telecharger(blob, nom);
      toast(`${nom} (${(blob.size / 1024).toFixed(0)} Ko)`);
    }
  } catch (e) { toast(e.message, true); } finally { busy(null); }
}
function ouvrirApercu(blob, nom) {
  modalBlob = blob; modalName = nom;
  $("#modalImg").src = URL.createObjectURL(blob);
  $("#modalTitle").textContent = nom;
  $("#modalInfo").textContent = `${(blob.size / 1024).toFixed(0)} Ko`;
  $("#modal").hidden = false;
}
$("#modalClose").onclick = () => { $("#modal").hidden = true; URL.revokeObjectURL($("#modalImg").src); };
$("#modalDownload").onclick = () => telecharger(modalBlob, modalName);
$("#modal").addEventListener("pointerdown", (e) => { if (e.target.id === "modal") $("#modalClose").click(); });
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("#modal").hidden) $("#modalClose").click(); });

document.querySelectorAll("[data-export]").forEach((b) => {
  b.onclick = () => exporter(b.dataset.export, null, b.dataset.export === "svg-pixels" ? "Génération du SVG…" : "Export…");
});
$("#vectorize").onclick = () => exporter("vectoriser", {
  mode: $("#vtMode").value, hierarchical: $("#vtHier").value,
  filter_speckle: +$("#vtSpeckle").value, color_precision: +$("#vtColor").value,
  layer_difference: +$("#vtLayer").value, corner_threshold: +$("#vtCorner").value,
}, "Vectorisation…");

applyView();
