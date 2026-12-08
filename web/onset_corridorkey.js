// On-Set Studio / web / onset_corridorkey.js
// Front end for On-Set Studio -- CorridorKey: Key a Clip (corridorkey-v5).
// v5 (2026-11-27): comments only.
// v4 (2026-11-27): first shipped in On-Set Studio.
//
// v3: with reuse = "newest key of this clip" the node is a loader; the
// picture also shows the box of the key in use (dashed), and a second line
// under it says which key that is. Refreshed when the clip or reuse
// changes and after every run.
//
// Draws a frame of the clip on the node. Drag a box on it: only what is
// inside the box is keyed (crew, stands and lamps outside it are ignored).
// One box for the whole shot. "Whole frame" clears it. Classic LiteGraph
// canvas only.
//
// JS_VERSION must equal MODULE_VERSION in onset_corridorkey.py. It is
// compared once at setup through /ping; a mismatch means the browser is
// running a stale copy (hard refresh: Ctrl+Shift+R).
//
// RULING, mirrored math: rhu, cropPixels and evenBox mirror onset_corridorkey.py,
// so the info row shows the
// exact pixels that will be keyed. Change both files together.
//
// RULING, what is saved: the box lives in the hidden keep_box widget as
// JSON fractions of the frame {x, y, w, h}, or "" for the whole frame. It is
// written on every drag step (a pointer-up can go
// missing). The frame shown is only a viewing choice, kept in the node's
// properties, so stepping frames never changes the key or its saved result.
//
// RULING, resize corner and draw height: a disabled
// spacer widget sits last so the node's resize corner still works, and the
// picture reads its real height from computedHeight.
//
// RULING, the info row shows what will run: it is computed from the saved
// widget value, not from the drawing.

import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";

const JS_VERSION = "corridorkey-v5";
const ROUTE = "/on-set-studio/corridorkey";
const NODE = "OnSetStudioCorridorKey";

const PAD = 10;
const BAR_H = 20;
const INFO_H = 28; // two lines (v3)
const GAP = 6;
const HANDLE = 7;
const MIN_DRAG = 4;
const SPACER_H = 12;
const EDITOR_MIN_H = 220;
const FONT = "Inter, 'Segoe UI', system-ui, sans-serif";

const COL = {
  box: "#34D399",
  used: "#FBBF24",
  dim: "rgba(0, 0, 0, 0.62)",
  btn: "#2B2D31",
  btnText: "#D4D6D8",
  btnOff: "#6B6F75",
  text: "#B9BCC0",
  warn: "#F87171",
  well: "#111214",
};

console.log(`[On-Set Studio] ${JS_VERSION} loaded`);

function toast(severity, summary, detail, life) {
  const t = app.extensionManager?.toast;
  if (t?.add) {
    t.add({ severity, summary, detail, life: life ?? 6000 });
    return;
  }
  console.log(`[On-Set Studio] ${summary}: ${detail}`);
}

async function checkVersion() {
  try {
    const res = await api.fetchApi(`${ROUTE}/ping`, { cache: "no-store" });
    const data = await res.json();
    if (data.module_version !== JS_VERSION) {
      toast(
        "warn",
        "CorridorKey version mismatch",
        `Browser has ${JS_VERSION}, server has ${data.module_version}. Hard refresh with Ctrl+Shift+R.`,
        12000
      );
    }
  } catch (err) {
    console.warn("[On-Set Studio] corridorkey ping failed", err);
  }
}

// ---------------------------------------------------------------------------
// Math mirrored from onset_corridorkey.py
// ---------------------------------------------------------------------------

const rhu = (v) => Math.floor(v + 0.5);
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

function cropPixels(crop, W, H, even) {
  let x0, y0, x1, y1;
  if (!crop) {
    [x0, y0, x1, y1] = [0, 0, W, H];
  } else {
    x0 = clamp(rhu(crop.x * W), 0, W - 1);
    y0 = clamp(rhu(crop.y * H), 0, H - 1);
    x1 = clamp(rhu((crop.x + crop.w) * W), x0 + 1, W);
    y1 = clamp(rhu((crop.y + crop.h) * H), y0 + 1, H);
  }
  if (even) {
    let cw = x1 - x0;
    let ch = y1 - y0;
    if (cw % 2) cw = cw > 1 ? cw - 1 : W >= 2 ? 2 : 1;
    if (ch % 2) ch = ch > 1 ? ch - 1 : H >= 2 ? 2 : 1;
    x0 = Math.min(x0, W - cw);
    y0 = Math.min(y0, H - ch);
    x1 = x0 + cw;
    y1 = y0 + ch;
  }
  return [x0, y0, x1, y1];
}

function evenBox(crop, W, H) {
  let [x0, y0, x1, y1] = cropPixels(crop, W, H, true);
  const cw = x1 - x0;
  const ch = y1 - y0;
  x0 -= x0 % 2;
  y0 -= y0 % 2;
  return [x0, y0, x0 + cw, y0 + ch];
}

// mirrors parse_box: "" or JSON fractions; a box covering everything is none
function parseBox(text) {
  const t = String(text || "").trim();
  if (!t) return null;
  try {
    const d = JSON.parse(t);
    const c = { x: +d.x, y: +d.y, w: +d.w, h: +d.h };
    if (![c.x, c.y, c.w, c.h].every(Number.isFinite)) return undefined;
    if (c.w <= 0 || c.h <= 0) return null;
    if (c.x <= 0.001 && c.y <= 0.001 && c.w >= 0.998 && c.h >= 0.998) return null;
    return c;
  } catch {
    return undefined; // unreadable: the node will say so too
  }
}

// ---------------------------------------------------------------------------
// Small drawing helpers
// ---------------------------------------------------------------------------

const inside = (px, py, r) => r && px >= r.x && px <= r.x + r.w && py >= r.y && py <= r.y + r.h;
const dist = (ax, ay, bx, by) => Math.hypot(ax - bx, ay - by);

function rectFromPoints(a, b) {
  return { x: Math.min(a.x, b.x), y: Math.min(a.y, b.y), w: Math.abs(a.x - b.x), h: Math.abs(a.y - b.y) };
}

function opposite(r, corner) {
  return {
    nw: { x: r.x + r.w, y: r.y + r.h },
    ne: { x: r.x, y: r.y + r.h },
    sw: { x: r.x + r.w, y: r.y },
    se: { x: r.x, y: r.y },
  }[corner];
}

function cornerAt(R, px, py) {
  const corners = { nw: [R.x, R.y], ne: [R.x + R.w, R.y], sw: [R.x, R.y + R.h], se: [R.x + R.w, R.y + R.h] };
  for (const [id, [cx, cy]] of Object.entries(corners)) {
    if (dist(px, py, cx, cy) <= HANDLE) return id;
  }
  return null;
}

function fitText(ctx, text, maxW) {
  if (ctx.measureText(text).width <= maxW) return text;
  let s = text;
  while (s.length > 1 && ctx.measureText(s + "...").width > maxW) s = s.slice(0, -1);
  return s + "...";
}

// ---------------------------------------------------------------------------
// Editor
// ---------------------------------------------------------------------------

function attachBox(node) {
  if (node.__dansCkBox) return node.__dansCkBox;
  const find = (name) => node.widgets?.find((w) => w.name === name);
  const w = {
    clip: find("clip_path"),
    colour: find("input_colour"),
    box: find("keep_box"),
    reuse: find("reuse"),
    rerun: find("rerun"),
  };
  if (!w.clip || !w.box) {
    console.warn("[On-Set Studio] corridorkey: expected widgets missing, box not attached");
    return null;
  }
  w.box.hidden = true;
  node.properties = node.properties || {};

  const st = {
    crop: null,
    used: null, // v3: the key in use { created, keep_box px, test } or null
    info: null, // { width, height, frames, name }
    img: null,
    url: null,
    message: "Type the clip path above",
    seq: 0,
    drag: null,
    L: null,
    buttons: [],
    cursorOwned: false,
    timer: null,
    destroyed: false,
  };

  const view = () => node.setDirtyCanvas(true, false);
  const frame = () => Math.max(0, Math.floor(+node.properties.dans_ck_frame || 0));
  const lastFrame = () => Math.max(0, (st.info?.frames || 1) - 1);

  function readBox() {
    const c = parseBox(w.box.value);
    st.crop = c === undefined ? null : c;
  }

  function writeBox() {
    const c = st.crop;
    w.box.value = c
      ? JSON.stringify({ x: +c.x.toFixed(6), y: +c.y.toFixed(6), w: +c.w.toFixed(6), h: +c.h.toFixed(6) })
      : "";
    node.graph?.setDirtyCanvas?.(true, true);
  }

  function clipQuery() {
    const path = String(w.clip.value || "").trim();
    const colour = String(w.colour?.value || "");
    return { path, colour };
  }

  async function reload() {
    const seq = ++st.seq;
    const { path, colour } = clipQuery();
    if (!path) {
      st.info = null;
      st.img = null;
      st.message = "Type the clip path above";
      view();
      return;
    }
    st.message = "Loading the clip";
    view();
    try {
      const res = await api.fetchApi(`${ROUTE}/probe?path=${encodeURIComponent(path)}`, { cache: "no-store" });
      const info = await res.json();
      if (seq !== st.seq || st.destroyed) return;
      if (!info.ok) {
        st.info = null;
        st.img = null;
        st.message = info.error || "Could not read the clip";
        view();
        return;
      }
      st.info = info;
      if (info.frames && frame() > info.frames - 1) node.properties.dans_ck_frame = info.frames - 1;
      refreshUsed();
      await loadFrame(seq, path, colour);
    } catch (err) {
      if (seq !== st.seq) return;
      st.info = null;
      st.message = `Could not read the clip: ${err}`;
      view();
    }
  }

  async function loadFrame(seq, path, colour) {
    st.message = `Loading frame ${frame()}`;
    view();
    const q = `path=${encodeURIComponent(path)}&n=${frame()}&colour=${encodeURIComponent(colour)}`;
    const res = await api.fetchApi(`${ROUTE}/frame?${q}`, { cache: "no-store" });
    if (seq !== st.seq || st.destroyed) return;
    if (!res.ok) {
      st.img = null;
      st.message = (await res.text()) || "Could not read the frame";
      view();
      return;
    }
    const blob = await res.blob();
    if (seq !== st.seq || st.destroyed) return;
    const url = URL.createObjectURL(blob);
    const img = new Image();
    img.onload = () => {
      if (seq !== st.seq || st.destroyed) {
        URL.revokeObjectURL(url);
        return;
      }
      if (st.url) URL.revokeObjectURL(st.url);
      st.url = url;
      st.img = img;
      st.message = "";
      view();
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      st.message = "The frame could not be shown";
      view();
    };
    img.src = url;
  }

  // v3: which key the node will hand out (reuse = newest key of this clip)
  async function refreshUsed() {
    const { path } = clipQuery();
    const loader = !w.reuse || String(w.reuse.value).startsWith("newest");
    if (!path || !loader) {
      st.used = null;
      view();
      return;
    }
    try {
      const res = await api.fetchApi(`${ROUTE}/newest?path=${encodeURIComponent(path)}`, { cache: "no-store" });
      const d = await res.json();
      st.used = d.ok && d.found ? d : null;
    } catch {
      st.used = null;
    }
    view();
  }

  function reloadSoon() {
    clearTimeout(st.timer);
    st.timer = setTimeout(reload, 500);
  }

  function gotoFrame(f) {
    node.properties.dans_ck_frame = clamp(Math.round(f), 0, lastFrame());
    const { path, colour } = clipQuery();
    if (path && st.info) loadFrame(++st.seq, path, colour).catch(() => {});
  }

  // ----- layout ------------------------------------------------------------

  let ed = null;

  function layout(width) {
    const top = ed?.y ?? 0;
    const height = Math.max(EDITOR_MIN_H, ed?.computedHeight ?? EDITOR_MIN_H);
    const x = PAD;
    const ww = Math.max(20, width - PAD * 2);
    const bar = { x, y: top + 2, w: ww, h: BAR_H };
    const bottom = top + height - 2;
    const info = { x, y: bottom - INFO_H, w: ww, h: INFO_H };
    const areaTop = bar.y + BAR_H + GAP;
    const area = { x, y: areaTop, w: ww, h: Math.max(0, info.y - GAP - areaTop) };
    let box = null;
    if (st.info?.width && st.info?.height && area.h > 12) {
      const aspect = st.info.width / st.info.height;
      let bw = area.w;
      let bh = bw / aspect;
      if (bh > area.h) {
        bh = area.h;
        bw = bh * aspect;
      }
      box = { x: area.x + (area.w - bw) / 2, y: area.y + (area.h - bh) / 2, w: bw, h: bh };
    }
    return { bar, info, area, box };
  }

  const toNorm = (box, px, py) => ({ x: (px - box.x) / box.w, y: (py - box.y) / box.h });
  const toNode = (box, r) => ({ x: box.x + r.x * box.w, y: box.y + r.y * box.h, w: r.w * box.w, h: r.h * box.h });
  const clampPt = (p) => ({ x: clamp(p.x, 0, 1), y: clamp(p.y, 0, 1) });

  // ----- drawing -----------------------------------------------------------

  function drawButton(ctx, r, label, id, off) {
    ctx.fillStyle = COL.btn;
    ctx.beginPath();
    ctx.roundRect ? ctx.roundRect(r.x, r.y, r.w, r.h, 4) : ctx.rect(r.x, r.y, r.w, r.h);
    ctx.fill();
    ctx.fillStyle = off ? COL.btnOff : COL.btnText;
    ctx.textAlign = "center";
    ctx.fillText(fitText(ctx, label, r.w - 6), r.x + r.w / 2, r.y + r.h / 2);
    ctx.textAlign = "left";
    st.buttons.push({ ...r, id, off });
  }

  function drawToolbar(ctx, bar) {
    let x = bar.x;
    const b = (label, id, width, off) => {
      drawButton(ctx, { x, y: bar.y, w: width, h: bar.h }, label, id, off);
      x += width + 4;
    };
    b("Whole frame", "clear", 84, !st.crop);
    const noClip = !st.info;
    b("<<", "back10", 26, noClip);
    b("<", "back1", 22, noClip);
    b(">", "fwd1", 22, noClip);
    b(">>", "fwd10", 26, noClip);
    const total = st.info?.frames ? ` of ${st.info.frames}` : "";
    ctx.fillStyle = COL.text;
    ctx.fillText(fitText(ctx, `frame ${frame()}${total}`, bar.x + bar.w - x), x + 2, bar.y + bar.h / 2);
  }

  function infoText() {
    if (!st.info) return "";
    const c = parseBox(w.box.value);
    if (c === undefined) return "keep_box cannot be read: press Whole frame and drag again";
    const W = st.info.width;
    const H = st.info.height;
    if (!c) {
      const loader = !w.reuse || String(w.reuse.value).startsWith("newest");
      if (loader && st.used && !w.rerun?.value) return "No box on this node (it loads the key below). Drag to set one for a new key.";
      return `Whole frame keyed (${W}x${H}). Drag on the picture to key only a part.`;
    }
    const [x0, y0, x1, y1] = evenBox(c, W, H);
    const share = Math.round((100 * (x1 - x0) * (y1 - y0)) / (W * H));
    return `Keep box ${x1 - x0}x${y1 - y0} at ${x0},${y0} (${share}% of the frame). Outside is ignored.`;
  }

  function usedText(rerun) {
    if (!st.info) return "";
    if (rerun) return "rerun is ticked: the next run keys again with this node's box and settings.";
    const loader = !w.reuse || String(w.reuse.value).startsWith("newest");
    if (!loader) return "Each box and setting is its own key (reuse: only if the settings match).";
    const u = st.used;
    if (!u) return "No key of this clip yet: the next run keys it.";
    const kb = u.keep_box;
    const b = kb ? `box ${kb[2] - kb[0]}x${kb[3] - kb[1]} at ${kb[0]},${kb[1]} (dashed)` : "whole frame";
    return `Key in use: ${u.created}${u.test ? " (a test key)" : ""}, ${b}.`;
  }

  function draw(ctx, width) {
    const L = layout(width);
    st.L = L;
    const rerun = !!w.rerun?.value;
    st.buttons = [];
    ctx.save();
    ctx.font = `11px ${FONT}`;
    ctx.textBaseline = "middle";
    drawToolbar(ctx, L.bar);

    ctx.fillStyle = COL.well;
    ctx.fillRect(L.area.x, L.area.y, L.area.w, L.area.h);
    if (L.box) {
      if (st.img) ctx.drawImage(st.img, L.box.x, L.box.y, L.box.w, L.box.h);
      else {
        ctx.fillStyle = "#1A1B1E";
        ctx.fillRect(L.box.x, L.box.y, L.box.w, L.box.h);
      }
      const kb = st.used?.keep_box;
      if (kb && st.info?.width && !rerun) {
        const Wp = st.info.width;
        const Hp = st.info.height;
        const R = toNode(L.box, { x: kb[0] / Wp, y: kb[1] / Hp, w: (kb[2] - kb[0]) / Wp, h: (kb[3] - kb[1]) / Hp });
        ctx.save();
        ctx.setLineDash?.([5, 4]);
        ctx.strokeStyle = COL.used;
        ctx.lineWidth = 1.5;
        ctx.strokeRect(R.x, R.y, R.w, R.h);
        ctx.restore();
      }
      const c = st.crop;
      if (c) {
        const R = toNode(L.box, c);
        ctx.fillStyle = COL.dim;
        ctx.fillRect(L.box.x, L.box.y, L.box.w, R.y - L.box.y);
        ctx.fillRect(L.box.x, R.y + R.h, L.box.w, L.box.y + L.box.h - (R.y + R.h));
        ctx.fillRect(L.box.x, R.y, R.x - L.box.x, R.h);
        ctx.fillRect(R.x + R.w, R.y, L.box.x + L.box.w - (R.x + R.w), R.h);
        ctx.strokeStyle = COL.box;
        ctx.lineWidth = 1.5;
        ctx.strokeRect(R.x, R.y, R.w, R.h);
        ctx.fillStyle = COL.box;
        for (const [hx, hy] of [[R.x, R.y], [R.x + R.w, R.y], [R.x, R.y + R.h], [R.x + R.w, R.y + R.h]]) {
          ctx.fillRect(hx - 3, hy - 3, 6, 6);
        }
      }
      if (st.message) {
        ctx.fillStyle = COL.text;
        ctx.fillText(fitText(ctx, st.message, L.box.w - 12), L.box.x + 6, L.box.y + 12);
      }
    } else if (L.area.h > 12) {
      ctx.fillStyle = COL.text;
      ctx.fillText(fitText(ctx, st.message || "No clip", L.area.w - 12), L.area.x + 6, L.area.y + L.area.h / 2);
    }

    const round6 = (c) => (c ? [c.x, c.y, c.w, c.h].map((v) => v.toFixed(5)).join(",") : "none");
    const shown = round6(st.crop);
    const saved = round6(parseBox(w.box.value) ?? null);
    if (!st.drag && shown !== saved) {
      ctx.fillStyle = COL.warn;
      ctx.fillText(fitText(ctx, "Box not saved to the node. Please report this.", L.info.w), L.info.x, L.info.y + L.info.h / 2);
    } else {
      ctx.fillStyle = COL.text;
      ctx.fillText(fitText(ctx, infoText(), L.info.w), L.info.x, L.info.y + 7);
    }
    ctx.fillStyle = COL.used;
    ctx.fillText(fitText(ctx, usedText(rerun), L.info.w), L.info.x, L.info.y + 21);
    ctx.restore();
  }

  // ----- interaction -------------------------------------------------------

  function pressButton(id) {
    if (id === "clear") {
      st.crop = null;
      writeBox();
    } else if (id === "back10") gotoFrame(frame() - 10);
    else if (id === "back1") gotoFrame(frame() - 1);
    else if (id === "fwd1") gotoFrame(frame() + 1);
    else if (id === "fwd10") gotoFrame(frame() + 10);
    view();
  }

  function startBox(px, py) {
    const box = st.L.box;
    const p = toNorm(box, px, py);
    const c = st.crop;
    if (c) {
      const R = toNode(box, c);
      const corner = cornerAt(R, px, py);
      if (corner) {
        st.drag = { mode: "resize", anchor: opposite(c, corner) };
        return true;
      }
      if (inside(px, py, R)) {
        st.drag = { mode: "move", off: { x: p.x - c.x, y: p.y - c.y } };
        return true;
      }
    }
    st.drag = { mode: "new", start: clampPt(p), px, py, prev: c ? { ...c } : null, active: false };
    return true;
  }

  function moveDrag(px, py) {
    const d = st.drag;
    const box = st.L?.box;
    if (!box) return;
    const p = clampPt(toNorm(box, px, py));
    if (d.mode === "new") {
      if (!d.active && dist(px, py, d.px, d.py) < MIN_DRAG) return;
      d.active = true;
      st.crop = rectFromPoints(d.start, p);
    } else if (d.mode === "resize") {
      st.crop = rectFromPoints(d.anchor, p);
    } else if (d.mode === "move") {
      const c = st.crop;
      c.x = clamp(p.x - d.off.x, 0, 1 - c.w);
      c.y = clamp(p.y - d.off.y, 0, 1 - c.h);
    }
    writeBox();
    view();
  }

  function endDrag() {
    const d = st.drag;
    st.drag = null;
    const box = st.L?.box;
    const tiny = (r) => !box || r.w * box.w < MIN_DRAG || r.h * box.h < MIN_DRAG;
    if (d.mode === "new" && d.active && st.crop && tiny(st.crop)) st.crop = d.prev;
    if (d.mode === "resize" && st.crop && tiny(st.crop)) st.crop = null;
    const c = st.crop;
    if (c && c.x < 0.001 && c.y < 0.001 && c.w > 0.998 && c.h > 0.998) st.crop = null;
    writeBox();
    view();
  }

  function onMouse(e, pos) {
    const type = String(e?.type || "").replace("mouse", "pointer");
    const [px, py] = pos;
    const L = st.L;
    if (!L) return false;
    if (type === "pointerdown") {
      if (st.drag) endDrag();
      const b = st.buttons.find((r) => inside(px, py, r));
      if (b) {
        if (!b.off) pressButton(b.id);
        return true;
      }
      if (L.box && st.img && inside(px, py, L.box)) return startBox(px, py);
      return false;
    }
    if (type === "pointermove") {
      if (!st.drag) return false;
      moveDrag(px, py);
      return true;
    }
    if (type === "pointerup") {
      if (!st.drag) return false;
      endDrag();
      return true;
    }
    return false;
  }

  function cursorAt(px, py) {
    const L = st.L;
    if (!L) return null;
    if (st.buttons.some((r) => inside(px, py, r))) return "pointer";
    if (!L.box || !st.img || !inside(px, py, L.box)) return null;
    const c = st.crop;
    if (c) {
      const R = toNode(L.box, c);
      const corner = cornerAt(R, px, py);
      if (corner) return corner === "nw" || corner === "se" ? "nwse-resize" : "nesw-resize";
      if (inside(px, py, R)) return "move";
    }
    return "crosshair";
  }

  // ----- widgets -----------------------------------------------------------

  ed = node.addCustomWidget({
    name: "corridorkey_box",
    type: "dans_corridorkey_box",
    value: "",
    serialize: false,
    options: { serialize: false },
    computeLayoutSize: () => ({ minHeight: EDITOR_MIN_H, maxHeight: 100000, minWidth: 0 }),
    draw: (ctx, _node, width) => draw(ctx, width),
    mouse: (e, pos) => onMouse(e, pos),
  });

  node.addCustomWidget({
    name: "corridorkey_spacer",
    type: "dans_corridorkey_spacer",
    value: "",
    serialize: false,
    disabled: true,
    options: { serialize: false },
    computeSize: (width) => [width ?? 0, SPACER_H],
    draw: () => {},
  });

  function hook(widget, fn) {
    if (!widget) return;
    const orig = widget.callback;
    widget.callback = function (...args) {
      const r = orig?.apply(this, args);
      fn();
      return r;
    };
  }
  hook(w.clip, reloadSoon);
  hook(w.colour, reload);
  hook(w.reuse, refreshUsed);
  hook(w.rerun, view);

  const api_ = {
    configure() {
      readBox();
      reload();
    },
    mouseMove(pos, canvas) {
      if (st.drag) return;
      const el = canvas?.canvas ?? app.canvas?.canvas;
      if (!el) return;
      const cursor = cursorAt(pos[0], pos[1]);
      if (cursor) {
        el.style.cursor = cursor;
        st.cursorOwned = true;
      } else if (st.cursorOwned) {
        el.style.cursor = "default";
        st.cursorOwned = false;
      }
    },
    mouseLeave() {
      if (!st.cursorOwned) return;
      const el = app.canvas?.canvas;
      if (el) el.style.cursor = "default";
      st.cursorOwned = false;
    },
    keyDown(e) {
      if (!st.info) return false;
      if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return false;
      const step = (e.shiftKey ? 10 : 1) * (e.key === "ArrowLeft" ? -1 : 1);
      gotoFrame(frame() + step);
      e.preventDefault();
      return true;
    },
    executed() {
      refreshUsed();
    },
    destroy() {
      st.destroyed = true;
      clearTimeout(st.timer);
      if (st.url) URL.revokeObjectURL(st.url);
    },
    // for tests
    _state: st,
  };

  readBox();
  reload();
  return api_;
}

// ---------------------------------------------------------------------------
// Registration
// ---------------------------------------------------------------------------

app.registerExtension({
  name: "OnSetStudio.CorridorKey",

  setup() {
    checkVersion();
    // v3: the node returns no picture to the page, so onExecuted never
    // fires for it; refresh "Key in use" on every CorridorKey node when a
    // run ends instead
    const refreshAll = () => {
      for (const n of app.graph?._nodes ?? []) n.__dansCkBox?.executed();
    };
    api.addEventListener?.("execution_success", refreshAll);
    api.addEventListener?.("execution_error", refreshAll);
  },

  async beforeRegisterNodeDef(nodeType, nodeData) {
    if (nodeData.name !== NODE) return;

    const onNodeCreated = nodeType.prototype.onNodeCreated;
    nodeType.prototype.onNodeCreated = function () {
      const r = onNodeCreated?.apply(this, arguments);
      this.__dansCkBox = attachBox(this);
      const min = this.computeSize();
      this.setSize([Math.max(min[0], 420), Math.max(this.size?.[1] ?? 0, min[1] + 120)]);
      return r;
    };

    const onConfigure = nodeType.prototype.onConfigure;
    nodeType.prototype.onConfigure = function () {
      const r = onConfigure?.apply(this, arguments);
      this.__dansCkBox?.configure();
      return r;
    };

    const onExecuted = nodeType.prototype.onExecuted;
    nodeType.prototype.onExecuted = function () {
      const r = onExecuted?.apply(this, arguments);
      this.__dansCkBox?.executed();
      return r;
    };

    const onRemoved = nodeType.prototype.onRemoved;
    nodeType.prototype.onRemoved = function () {
      this.__dansCkBox?.destroy();
      return onRemoved?.apply(this, arguments);
    };

    const onMouseMove = nodeType.prototype.onMouseMove;
    nodeType.prototype.onMouseMove = function (e, pos, canvas) {
      const r = onMouseMove?.apply(this, arguments);
      this.__dansCkBox?.mouseMove(pos, canvas);
      return r;
    };

    const onKeyDown = nodeType.prototype.onKeyDown;
    nodeType.prototype.onKeyDown = function (e) {
      const r = onKeyDown?.apply(this, arguments);
      this.__dansCkBox?.keyDown(e);
      return r;
    };

    const onMouseLeave = nodeType.prototype.onMouseLeave;
    nodeType.prototype.onMouseLeave = function () {
      const r = onMouseLeave?.apply(this, arguments);
      this.__dansCkBox?.mouseLeave();
      return r;
    };
  },
});
