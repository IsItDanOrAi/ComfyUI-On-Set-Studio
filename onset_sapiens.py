# On-Set Studio -- SAPIENS2 (sapiens-v5).
#
# 2026-10-29: normals of his REAL body from the footage, for relighting
# the keyed actor (the stand-in body's normals are a smooth naked shape; his
# jacket folds, straps and helmet are not on it), and body-part masks for
# grading (pick his face and colour-match it).
#
# Uses Meta's Sapiens2 through kijai's ComfyUI-Sapiens2 pack: wire its
# "Sapiens2 Loader" into this node, a normal checkpoint and/or a seg
# checkpoint (models/sapiens2). Nothing is installed by this pack, and no
# model is shipped with it. The Sapiens2 pack is only needed when this node
# runs; without it the node is still listed and says what is missing.
#
# What this node adds over the Sapiens2 pack's own nodes:
#
# 1. PLAIN ATTENTION for its own run. With --use-ck-attention ComfyUI's
#    optimized_attention is Comfy Kitchen's INT8 attention for anything that
#    is not float32, and Sapiens2 runs in half precision: INT8 attention
#    wrecks a vision transformer's features (the same fault Body Track hit,
#    bodytrack-v2). While this node runs, the Sapiens2 backbone's module uses
#    PyTorch's own attention; it is put back afterwards, so every other model
#    keeps Comfy Kitchen.
#
# 2. IT LOOKS AT HIM, NOT THE FRAME. Sapiens2 sees a 768x1024 portrait
#    picture. Fed a whole 2048x1156 landscape frame, a crouching man can end
#    up about 150 pixels tall in it. This node crops round his matte (a steady
#    box for the clip by default, so the detail does not flicker with the
#    box), feeds that, and puts the answer back where it came from at full
#    size.
#
# 3. ON-SET'S NORMAL PACKING. Camera space, x right, y UP, z toward the
#    camera, stored as (n + 1) / 2, black outside him: exactly what On-Set's
#    "Body: normals, camera space" pass writes, so a compositor treats both
#    the same way. Which way the model's own axes point is MEASURED from his
#    outline (a surface at the edge of his silhouette faces outwards, and
#    everything the camera sees faces the camera), not assumed; the report
#    says what it found, and the "axes" setting can lock it.
#
# 4. OUTPUTS AS IMAGES (v2). normals (packed as above), parts (one colour
#    per body part), parts_id (grey = part number / 255) and his matte, each
#    its own output, for whatever saves your frames.
#
# Albedo (his colour with the light taken out) is in the Sapiens2 paper but
# Meta has not released those checkpoints (2026-10). When they are, this is
# where it goes.

import math
import os
import sys
import time

import numpy as np

SAPIENS_VERSION = "sapiens-v5"
# v5 (2026-11-27): a fourth source, "Folder of frames": paste the path of any
# folder of PNG frames into frames_folder, and optionally a folder of his
# matte frames into matte_folder. Works with frames from any tool. The
# Project: Save source is unchanged and reads its folders through the same
# code (_folder_source), so it gives the same frames as v4. The two new
# inputs come LAST, so saved workflows keep their widget order.
# v4 (2026-11-27): comments and the report's last line only; no other change.
# v3 (2026-10-29): a third source, "Project: Save folder": a project folder
# under output/projects (project.json and a folder of frames per label), any
# label's current save of frames (project_frames), with an optional matte from
# another label (project_matte). With no matte and the parts model wired, the
# parts model finds him first (one extra pass over the whole frame), so the
# crop still lands on him.
# v2 (2026-10-29, first real runs: the normals flickered a little on the
# chest, and the body parts more, with grey patches coming and going on the
# stomach):
#   - STEADY, GUIDED BY THE FOOTAGE. Sapiens2 looks at each frame on its own,
#     so where the picture barely changes its answer still wobbles. Each
#     frame's answer is now averaged with its neighbours', pixel by pixel,
#     but only where the footage itself is the same in both frames (a moving
#     arm keeps its own frame's answer). Done in the crop's own space, where
#     the steady box makes every frame line up. Normals are averaged then
#     made unit length again; parts are averaged as probabilities, then the
#     likeliest part is taken.
#   - NO FOLDERS OF ITS OWN. The outputs are images, saved by whatever node
#     you wire them to. "name" and the "folder" output are gone; a "parts_id" output is new (grey = part
#     number / 255, exact in any 8-bit PNG). Re-add the node: its settings
#     moved.

# the model's input, height x width (Sapiens2's native 1K portrait)
MODEL_H, MODEL_W = 1024, 768
IMAGENET_MEAN = (123.675, 116.28, 103.53)
IMAGENET_STD = (58.395, 57.12, 57.375)

SOURCES = ["Actor card (plate cache)", "images input (+ mask)", "Project: Save folder",
           "Folder of frames (PNG)"]  # v5: the fourth
NO_MATTE = "(none: the parts model finds him)"
AROUND = ["grey (set removed)", "as filmed"]
CROPS = ["steady box (one for the clip)", "follow him (box moves, size steady)",
         "whole frame"]

# Sapiens2 body-part classes, upstream order (29; "Eyeglass" is new in v2)
PART_NAMES = [
    "Background", "Apparel", "Eyeglass", "Face_Neck", "Hair", "Left_Foot",
    "Left_Hand", "Left_Lower_Arm", "Left_Lower_Leg", "Left_Shoe", "Left_Sock",
    "Left_Upper_Arm", "Left_Upper_Leg", "Lower_Clothing", "Right_Foot",
    "Right_Hand", "Right_Lower_Arm", "Right_Lower_Leg", "Right_Shoe",
    "Right_Sock", "Right_Upper_Arm", "Right_Upper_Leg", "Torso",
    "Upper_Clothing", "Lower_Lip", "Upper_Lip", "Lower_Teeth", "Upper_Teeth",
    "Tongue",
]
# one clear colour per part, left and right kept apart (left cooler, right
# warmer), skin parts in skin-ish tones so the picture reads at a glance
PART_COLOURS = [
    (0, 0, 0),        # Background
    (120, 120, 140),  # Apparel
    (0, 230, 230),    # Eyeglass
    (255, 200, 150),  # Face_Neck
    (110, 70, 30),    # Hair
    (60, 90, 200),    # Left_Foot
    (90, 160, 255),   # Left_Hand
    (70, 200, 255),   # Left_Lower_Arm
    (40, 120, 220),   # Left_Lower_Leg
    (30, 60, 150),    # Left_Shoe
    (130, 150, 230),  # Left_Sock
    (0, 170, 200),    # Left_Upper_Arm
    (20, 90, 170),    # Left_Upper_Leg
    (150, 110, 60),   # Lower_Clothing
    (200, 80, 50),    # Right_Foot
    (255, 140, 80),   # Right_Hand
    (255, 190, 60),   # Right_Lower_Arm
    (230, 110, 40),   # Right_Lower_Leg
    (150, 50, 30),    # Right_Shoe
    (240, 150, 130),  # Right_Sock
    (255, 220, 0),    # Right_Upper_Arm
    (190, 80, 20),    # Right_Upper_Leg
    (80, 200, 90),    # Torso
    (60, 150, 70),    # Upper_Clothing
    (220, 60, 90),    # Lower_Lip
    (240, 90, 120),   # Upper_Lip
    (245, 245, 235),  # Lower_Teeth
    (255, 255, 250),  # Upper_Teeth
    (200, 40, 70),    # Tongue
]

# Axis settings. A "convention" is how the model's own x, y, z point; this
# node turns it into On-Set's x right, y up, z toward the camera.
AXES_AUTO = "auto (measured from his outline)"
AXES_FIXED = {
    "model: x right, y up, z to camera (no change)": ((0, 1), (1, 1), (2, 1)),
    "model: x right, y down, z to camera": ((0, 1), (1, -1), (2, 1)),
    "model: x right, y down, z away (OpenCV)": ((0, 1), (1, -1), (2, -1)),
    "model: x right, y up, z away": ((0, 1), (1, 1), (2, -1)),
}
AXES = [AXES_AUTO] + list(AXES_FIXED)


# ------------------------------------------------------------------ helpers
def matte_box(alpha, thresh=0.5, min_px=200):
    """xyxy box of the matte, ignoring specks; None when he is not there.
    (The same rule as Body Track's.)"""
    m = alpha > thresh
    if int(m.sum()) < min_px:
        return None
    rows = np.nonzero(m.sum(axis=1) >= 3)[0]
    cols = np.nonzero(m.sum(axis=0) >= 3)[0]
    if rows.size == 0 or cols.size == 0:
        return None
    return np.array([cols[0], rows[0], cols[-1] + 1, rows[-1] + 1], dtype=np.float64)


def fit_box(box, margin, W, H):
    """Grow a box by margin (a share of its larger side), then widen or heighten
    it to the model's 3:4 shape. May reach past the frame; the crop pads.
    Returns integer [x0, y0, x1, y1]."""
    x0, y0, x1, y1 = [float(v) for v in box]
    bw, bh = max(x1 - x0, 1.0), max(y1 - y0, 1.0)
    pad = max(bw, bh) * float(margin)
    bw, bh = bw + 2 * pad, bh + 2 * pad
    want = MODEL_W / float(MODEL_H)
    if bw / bh < want:
        bw = bh * want
    else:
        bh = bw / want
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    # never smaller than the model's own size would make pointless upscaling
    # worse; it is fine to be bigger than the frame (padding)
    return [int(math.floor(cx - bw / 2)), int(math.floor(cy - bh / 2)),
            int(math.floor(cx - bw / 2)) + int(round(bw)),
            int(math.floor(cy - bh / 2)) + int(round(bh))]


def plan_boxes(boxes, mode, margin, W, H, window=9):
    """One crop box per frame. boxes: list of xyxy or None (no matte).
    steady: the union of every frame's box, the same for all.
    follow: the box centre follows him (smoothed over `window` frames), the
            size is the largest needed, so the scale never changes.
    whole frame / no matte anywhere: the frame itself, padded to 3:4."""
    n = len(boxes)
    have = [b for b in boxes if b is not None]
    whole = fit_box([0, 0, W, H], 0.0, W, H)
    if mode == CROPS[2] or not have:
        return [whole] * n
    if mode == CROPS[0]:
        u = np.array(have)
        union = [u[:, 0].min(), u[:, 1].min(), u[:, 2].max(), u[:, 3].max()]
        return [fit_box(union, margin, W, H)] * n
    # follow: fill gaps with the nearest known box, smooth the centres
    filled = []
    last = None
    for b in boxes:
        last = b if b is not None else last
        filled.append(last)
    nxt = None
    for i in range(n - 1, -1, -1):
        nxt = boxes[i] if boxes[i] is not None else nxt
        if filled[i] is None:
            filled[i] = nxt
    arr = np.array(filled, dtype=np.float64)
    cx = (arr[:, 0] + arr[:, 2]) / 2
    cy = (arr[:, 1] + arr[:, 3]) / 2
    sw = float((arr[:, 2] - arr[:, 0]).max())
    sh = float((arr[:, 3] - arr[:, 1]).max())
    k = max(1, int(window)) // 2

    def smooth(v):
        out = np.empty_like(v)
        for i in range(n):
            out[i] = v[max(0, i - k):i + k + 1].mean()
        return out

    cx, cy = smooth(cx), smooth(cy)
    return [fit_box([cx[i] - sw / 2, cy[i] - sh / 2, cx[i] + sw / 2, cy[i] + sh / 2],
                    margin, W, H) for i in range(n)]


def overlap(box, W, H):
    """The part of a crop box inside the frame: (frame x0, y0, x1, y1) and the
    same region in the crop's own pixels (cx0, cy0)."""
    x0, y0, x1, y1 = box
    fx0, fy0, fx1, fy1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    return fx0, fy0, fx1, fy1, fx0 - x0, fy0 - y0


# ------------------------------------------------------- axis conventions
def _signed_perms():
    import itertools
    out = []
    for perm in itertools.permutations(range(3)):
        for signs in itertools.product((1, -1), repeat=3):
            # output axis j = signs[j] * model axis perm[j]
            out.append(tuple((perm[j], signs[j]) for j in range(3)))
    return out


SIGNED_PERMS = _signed_perms()


def apply_axes(n, axes):
    """n: [..., 3] model normals. axes: ((src, sign) for out x, y, z)."""
    return np.stack([n[..., s] * g for s, g in axes], axis=-1)


def describe_axes(axes):
    """How the MODEL's own axes point, in words."""
    words = {0: ("right", "left"), 1: ("up", "down"), 2: ("to camera", "away")}
    model = [None, None, None]
    for out_axis, (src, sign) in enumerate(axes):
        model[src] = words[out_axis][0 if sign > 0 else 1]
    return "model: x %s, y %s, z %s" % tuple(model)


def _box_blur(m, r):
    """Separable box blur, edges clamped. m: [H, W] float."""
    if r <= 0:
        return m
    k = 2 * r + 1
    p = np.pad(m, r, mode="edge")
    c = np.cumsum(np.cumsum(p, axis=0), axis=1)
    c = np.pad(c, ((1, 0), (1, 0)))
    s = c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]
    return s / float(k * k)


def measure_axes(samples, radius=4):
    """Which of the 48 axis conventions fits his outline best.
    samples: list of (raw normals [H, W, 3] float, matte [H, W] bool).
    Rule 1: just inside the silhouette, a surface faces OUTWARDS across the
            picture (image right = +x, image up = +y).
    Rule 2: everything the camera sees faces the camera (+z), on average.
    Returns (axes, score, runner-up score, details)."""
    edge_n, edge_o, inner_z = [], [], []
    for raw, m in samples:
        mf = m.astype(np.float64)
        b = _box_blur(mf, radius)
        gy, gx = np.gradient(b)
        g = np.sqrt(gx * gx + gy * gy)
        sel = m & (b > 0.5) & (b < 0.95) & (g > 1e-3)
        if int(sel.sum()) < 50:
            continue
        # outward across the picture: against the gradient; image y is down,
        # so "up" is -gy
        ox, oy = -gx[sel] / g[sel], gy[sel] / g[sel]
        edge_n.append(raw[sel])
        edge_o.append(np.stack([ox, oy], axis=-1))
        inner_z.append(raw[m & (b >= 0.95)])
    if not edge_n:
        return None, 0.0, 0.0, "his outline is too small to measure"
    N = np.concatenate(edge_n)
    O = np.concatenate(edge_o)
    Z = np.concatenate(inner_z) if inner_z else N
    N = N / np.clip(np.linalg.norm(N, axis=-1, keepdims=True), 1e-6, None)
    Z = Z / np.clip(np.linalg.norm(Z, axis=-1, keepdims=True), 1e-6, None)
    scores = []
    for axes in SIGNED_PERMS:
        e = apply_axes(N, axes)
        z = apply_axes(Z, axes)
        s_edge = float((e[:, 0] * O[:, 0] + e[:, 1] * O[:, 1]).mean())
        s_z = float(z[:, 2].mean())
        scores.append((s_edge + 0.5 * s_z, s_edge, s_z, axes))
    scores.sort(key=lambda t: -t[0])
    best, second = scores[0], scores[1]
    det = "edge agreement %.2f, facing the camera %.2f (1 = perfect), next best %.2f" % (
        best[1], best[2], second[0])
    return best[3], best[0], second[0], det


# ------------------------------------------------------------------ parts
def colour_parts(ids):
    pal = np.array(PART_COLOURS, dtype=np.uint8)
    return pal[np.clip(ids, 0, len(pal) - 1)]


# ------------------------------------------------------------ v2: steady
def _box_blur_t(x, r):
    """[C, H, W] torch, separable box blur, edges clamped."""
    import torch.nn.functional as F
    if r <= 0:
        return x
    k = 2 * r + 1
    y = F.pad(x[None], (r, r, r, r), mode="replicate")
    y = F.avg_pool2d(y, (k, 1), stride=1)
    y = F.avg_pool2d(y, (1, k), stride=1)
    return y[0]


def steady_stack(outs, guides, radius, tol, unit=False):
    """outs: per frame [C, h, w] (float, CPU), guides: per frame [1, H, W]
    footage brightness 0..1 at any size. Each frame is averaged with up to
    `radius` neighbours each side, weighted by distance in time and by how
    alike the footage is at that pixel (exp(-(difference / tol)^2 / 2)).
    unit: renormalise (normals). Returns the new list."""
    import torch
    import torch.nn.functional as F
    n = len(outs)
    if radius <= 0 or n < 2:
        return outs
    h, w = outs[0].shape[-2:]
    g = [F.interpolate(gi[None].float(), size=(h, w), mode="area")[0] for gi in guides]
    g = [_box_blur_t(gi, 1) for gi in g]
    sig_t = max(0.5, radius / 1.5)
    res = []
    for t in range(n):
        num = outs[t].float().clone()
        den = torch.ones((1, h, w))
        for k in range(-radius, radius + 1):
            j = t + k
            if k == 0 or j < 0 or j >= n:
                continue
            d = (g[t] - g[j]).abs()
            wk = math.exp(-0.5 * (k / sig_t) ** 2) * torch.exp(-0.5 * (d / max(tol, 1e-4)) ** 2)
            num += wk * outs[j].float()
            den += wk
        v = num / den
        if unit:
            v = v / v.norm(dim=0, keepdim=True).clamp(min=1e-6)
        res.append(v)
    return res


# ------------------------------------------------------ ComfyUI-side pieces
def _sapiens_task(model):
    try:
        patcher, task = model
        return patcher, task
    except Exception:
        raise RuntimeError("Expected a SAPIENS2_MODEL from the Sapiens2 pack's "
                           "'Sapiens2 Loader' node")


class plain_attention:
    """While inside: the Sapiens2 backbone uses PyTorch's own attention,
    whatever --use-ck-attention chose. The backbone module imported
    optimized_attention by name, so that name in THAT module is the one to
    swap; it is found from the loaded model itself, not from a path."""

    def __init__(self, patchers):
        self.patchers = [p for p in patchers if p is not None]
        self.saved = []
        self.was = ""

    def __enter__(self):
        try:
            import comfy.ldm.modules.attention as A
        except Exception as e:
            self.was = "left alone (%s)" % e
            return self
        plain = A.attention_pytorch
        seen = set()
        names = []
        for p in self.patchers:
            bb = getattr(getattr(p, "model", None), "backbone", None)
            mod = sys.modules.get(type(bb).__module__) if bb is not None else None
            if mod is None or id(mod) in seen:
                continue
            seen.add(id(mod))
            cur = getattr(mod, "optimized_attention", None)
            if cur is None:
                continue
            names.append(getattr(cur, "__name__", str(cur)))
            self.saved.append((mod, "optimized_attention", cur))
            setattr(mod, "optimized_attention", plain)
        self.was = ("%s, swapped for attention_pytorch while this node ran"
                    % ", ".join(sorted(set(names)))) if names else \
            "not found in the Sapiens2 backbone (left alone)"
        return self

    def __exit__(self, *exc):
        for mod, name, val in self.saved:
            setattr(mod, name, val)
        return False


def _free(patchers):
    """Unload just these models from the GPU (the rest stay)."""
    try:
        import comfy.model_management as mm
    except Exception as e:
        return "not freed (%s)" % e
    n = 0
    try:
        for i in range(len(mm.current_loaded_models) - 1, -1, -1):
            lm = mm.current_loaded_models[i]
            m = getattr(lm, "model", None)
            for p in patchers:
                if p is None:
                    continue
                if m is p or (hasattr(m, "is_clone") and m.is_clone(p)):
                    lm.model_unload()
                    mm.current_loaded_models.pop(i)
                    n += 1
                    break
        mm.soft_empty_cache()
    except Exception as e:
        return "partly freed (%s)" % e
    return "freed (%d model%s unloaded)" % (n, "" if n == 1 else "s")


def _crop_batch(frames, boxes, grey, device, dtype):
    """frames: list of float [H, W, 3] 0..1 (numpy). Returns the model input
    [B, 3, 1024, 768] on device, normalised."""
    import torch
    import torch.nn.functional as F
    out = []
    for img, box in zip(frames, boxes):
        H, W = img.shape[:2]
        x0, y0, x1, y1 = box
        cw, chh = x1 - x0, y1 - y0
        canvas = np.full((chh, cw, 3), 0.5 if grey else 0.0, dtype=np.float32)
        fx0, fy0, fx1, fy1, cx0, cy0 = overlap(box, W, H)
        if fx1 > fx0 and fy1 > fy0:
            canvas[cy0:cy0 + (fy1 - fy0), cx0:cx0 + (fx1 - fx0)] = img[fy0:fy1, fx0:fx1]
        t = torch.from_numpy(canvas).permute(2, 0, 1)[None].float()
        t = F.interpolate(t, size=(MODEL_H, MODEL_W), mode="bilinear",
                          align_corners=False, antialias=True)
        out.append(t)
    x = torch.cat(out, 0).to(device) * 255.0
    mean = torch.tensor(IMAGENET_MEAN, device=device).view(1, 3, 1, 1)
    std = torch.tensor(IMAGENET_STD, device=device).view(1, 3, 1, 1)
    return ((x - mean) / std).to(dtype)


def _uncrop(y, box, W, H, mode):
    """y: [C, h, w] model output (torch). Back to the crop box's pixels and
    the part of it inside the frame. Returns (array [h', w', C], region)."""
    import torch.nn.functional as F
    x0, y0, x1, y1 = box
    fx0, fy0, fx1, fy1, cx0, cy0 = overlap(box, W, H)
    if fx1 <= fx0 or fy1 <= fy0:
        return None, None
    t = F.interpolate(y[None].float(), size=(y1 - y0, x1 - x0), mode=mode,
                      align_corners=False)[0]
    t = t[:, cy0:cy0 + (fy1 - fy0), cx0:cx0 + (fx1 - fx0)]
    return t, (fx0, fy0, fx1, fy1)


def run_models(frames, boxes, normal_patcher, parts_patcher, batch, grey,
               steady=0, tol=0.04, pbar=None):
    """Runs the models over the crops, steadies their answers in the crop's
    space (v2), and puts them back in the frame. Returns (raw normals list of
    [H, W, 3] float32 unit vectors in the MODEL's axes or None, part ids list
    of [H, W] uint8 or None)."""
    import torch
    import torch.nn.functional as F
    import comfy.model_management as mm
    nf = len(frames)
    guides = [None] * nf
    got = {}
    for patcher, kind in ((normal_patcher, "normal"), (parts_patcher, "seg")):
        if patcher is None:
            continue
        mm.load_model_gpu(patcher)
        dev = patcher.load_device
        outs = [None] * nf
        for i in range(0, nf, max(1, int(batch))):
            fs, bs = frames[i:i + batch], boxes[i:i + batch]
            x = _crop_batch(fs, bs, grey, dev, torch.float16)
            if guides[i] is None:
                std = torch.tensor(IMAGENET_STD, device=x.device).view(1, 3, 1, 1)
                mean = torch.tensor(IMAGENET_MEAN, device=x.device).view(1, 3, 1, 1)
                rgb = (x.float() * std + mean) / 255.0
                lum = (0.2126 * rgb[:, 0:1] + 0.7152 * rgb[:, 1:2] + 0.0722 * rgb[:, 2:3])
                lum = F.interpolate(lum, scale_factor=0.5, mode="area")
                for j in range(len(fs)):
                    guides[i + j] = lum[j].half().cpu()
            with torch.inference_mode():
                y = patcher.model(x)
            for j in range(len(fs)):
                if kind == "normal":
                    v = y[j].float()
                    v = v / v.norm(dim=0, keepdim=True).clamp(min=1e-6)
                else:
                    v = torch.softmax(y[j].float(), dim=0)
                    if v.shape[-2] > 512:
                        v = F.interpolate(v[None], size=(512, 384), mode="area")[0]
                outs[i + j] = v.half().cpu()
            del x, y
            if pbar is not None:
                pbar.update(len(fs))
        got[kind] = outs
    if steady > 0:
        for kind in got:
            got[kind] = steady_stack(got[kind], guides, int(steady), float(tol),
                                     unit=(kind == "normal"))
    normals = [None] * nf if "normal" in got else None
    parts = [None] * nf if "seg" in got else None
    for i in range(nf):
        H, W = frames[i].shape[:2]
        if normals is not None:
            t, reg = _uncrop(got["normal"][i].float(), boxes[i], W, H, "bilinear")
            full = np.zeros((H, W, 3), np.float32)
            if t is not None:
                t = t / t.norm(dim=0, keepdim=True).clamp(min=1e-6)
                fx0, fy0, fx1, fy1 = reg
                full[fy0:fy1, fx0:fx1] = t.permute(1, 2, 0).numpy()
            normals[i] = full
        if parts is not None:
            t, reg = _uncrop(got["seg"][i].float(), boxes[i], W, H, "bilinear")
            ids = np.zeros((H, W), np.uint8)
            if t is not None:
                fx0, fy0, fx1, fy1 = reg
                ids[fy0:fy1, fx0:fx1] = t.argmax(0).to(torch.uint8).numpy()
            parts[i] = ids
    return normals, parts


# ------------------------------------------------------------------- frames
def _card_source(card, first, count):
    from .onset_bodytrack import _card_frames, _load_rgba
    paths = _card_frames(card)
    i0 = max(1, int(first)) - 1
    idx = list(range(i0, len(paths)))
    if count and count > 0:
        idx = idx[:int(count)]
    if not idx:
        raise RuntimeError("No frames: the card has %d, first frame %d" % (len(paths), first))
    frames, mattes = [], []
    for k in idx:
        rgba = _load_rgba(paths[k])
        frames.append(rgba[..., :3].astype(np.float32) / 255.0)
        mattes.append(rgba[..., 3].astype(np.float32) / 255.0)
    return [k + 1 for k in idx], frames, mattes


def _image_source(images, mask, first, count):
    n = int(images.shape[0])
    i0 = max(1, int(first)) - 1
    idx = list(range(i0, n))
    if count and count > 0:
        idx = idx[:int(count)]
    if not idx:
        raise RuntimeError("No frames: the images input has %d, first frame %d" % (n, first))
    frames, mattes = [], []
    H, W = int(images.shape[1]), int(images.shape[2])
    for k in idx:
        frames.append(np.clip(images[k, ..., :3].detach().float().cpu().numpy(), 0, 1))
        if mask is None:
            mattes.append(None)
            continue
        m = mask[min(k, int(mask.shape[0]) - 1)] if mask.dim() == 3 else mask
        m = m.detach().float().cpu().numpy()
        if m.shape != (H, W):
            from PIL import Image
            m = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).resize(
                (W, H), Image.BILINEAR)).astype(np.float32) / 255.0
        mattes.append(m)
    return [k + 1 for k in idx], frames, mattes


# ------------------------------------------------------- v3: Project: Save
def _projects_root():
    try:
        import folder_paths
        return os.path.join(folder_paths.get_output_directory(), "projects")
    except Exception:
        return os.path.abspath(os.path.join("output", "projects"))


def project_saves():
    """{"<project> / <label>": folder of frames} for every label's current
    save that is a folder of pictures (Project: Save writes a batch as one)."""
    import json
    out = {}
    root = _projects_root()
    if not os.path.isdir(root):
        return out
    for proj in sorted(os.listdir(root)):
        pj = os.path.join(root, proj, "project.json")
        if proj.startswith((".", "_")) or not os.path.isfile(pj):
            continue
        try:
            with open(pj, "r", encoding="utf-8") as f:
                doc = json.load(f)
        except Exception:
            continue
        seen = set()
        for e in reversed(doc.get("saves") or []):
            lab = e.get("label") or ""
            if lab in seen or e.get("replaced"):
                continue
            folder = next((f for f in e.get("files") or [] if os.path.isdir(f)), None)
            if folder and any(n.lower().endswith(".png") for n in os.listdir(folder)):
                seen.add(lab)
                out["%s / %s" % (proj, lab)] = folder
    return out


def project_names():
    return sorted(project_saves()) or ["(no Project: Save frames yet)"]


def _project_folder(key):
    saves = project_saves()
    if key not in saves:
        raise RuntimeError("No Project: Save frames for '%s' (press R in the graph after "
                           "a new save, so the list is fresh)" % key)
    return saves[key]


def _read_folder(folder):
    from PIL import Image
    names = sorted(n for n in os.listdir(folder) if n.lower().endswith(".png"))
    out = []
    for n in names:
        im = Image.open(os.path.join(folder, n))
        if im.mode in ("I;16", "I;16B", "I"):
            a = np.asarray(im, dtype=np.float32) / 65535.0
            a = np.repeat(a[..., None], 3, -1)
        else:
            a = np.asarray(im.convert("RGB")).astype(np.float32) / 255.0
        out.append(a)
    return out


def _project_source(key, matte_key, first, count):
    matte = _project_folder(matte_key) if matte_key and matte_key != NO_MATTE else None
    return _folder_source(_project_folder(key), matte, first, count, key)


def _clean_folder(p):
    """v5: a pasted path. Windows' Copy as path wraps it in quotes."""
    p = os.path.expandvars((p or "").strip().strip('"').strip("'"))
    return os.path.abspath(p) if p else ""


def _png_folder(path, what):
    """v5: the folder, checked, with a plain message when it will not do."""
    f = _clean_folder(path)
    if not f:
        raise RuntimeError("source = Folder of frames needs %s: paste the path of a "
                           "folder of PNG frames" % what)
    if not os.path.isdir(f):
        raise RuntimeError("%s is not a folder: %s" % (what, f))
    if not any(n.lower().endswith(".png") for n in os.listdir(f)):
        raise RuntimeError("no PNG frames in %s (%s). The frames are read in name "
                           "order, so number them (frame_00001.png ...)" % (what, f))
    return f


def _folder_source(frames_dir, matte_dir, first, count, key):
    """v5: frames (and an optional matte) from two folders of PNGs, in name
    order. Used by the Project: Save source (v3, the same code as before)
    and by the Folder of frames source."""
    frames = _read_folder(frames_dir)
    mattes = None
    if matte_dir:
        mf = _read_folder(matte_dir)
        mattes = [(0.2126 * m[..., 0] + 0.7152 * m[..., 1] + 0.0722 * m[..., 2]) for m in mf]
    i0 = max(1, int(first)) - 1
    idx = list(range(i0, len(frames)))
    if count and count > 0:
        idx = idx[:int(count)]
    if not idx:
        raise RuntimeError("No frames: '%s' has %d, first frame %d" % (key, len(frames), first))
    fr = [frames[k] for k in idx]
    if mattes is None:
        return [k + 1 for k in idx], fr, [None] * len(idx)
    H, W = fr[0].shape[:2]
    ms = []
    for k in idx:
        m = mattes[min(k, len(mattes) - 1)]
        if m.shape != (H, W):
            from PIL import Image
            m = np.asarray(Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8)).resize(
                (W, H), Image.BILINEAR)).astype(np.float32) / 255.0
        ms.append(m)
    return [k + 1 for k in idx], fr, ms


# --------------------------------------------------------------------- node
def card_names():
    try:
        from .onset_bodytrack import plate_names
        return plate_names()
    except Exception:
        return ["(no plate caches yet)"]


class OnSetStudioSapiens2:
    """His normals and body parts from the footage (Sapiens2)."""

    CATEGORY = "On-Set Studio"
    FUNCTION = "run"
    RETURN_TYPES = ("IMAGE", "IMAGE", "IMAGE", "MASK", "STRING")
    RETURN_NAMES = ("normals", "parts", "parts_id", "matte", "report")
    OUTPUT_NODE = True

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "source": (SOURCES, {
                    "default": SOURCES[0],
                    "tooltip": "Actor card: his cut-out frames from the plate cache "
                               "(the matte comes with them). Images: any frames, "
                               "with his matte on the mask input. Folder of frames "
                               "(v5): a folder of PNGs, set in frames_folder below."}),
                "actor_card": (card_names(), {
                    "tooltip": "The plate cache your Actor card uses (source = "
                               "Actor card)."}),
                "project_frames": (project_names(), {
                    "tooltip": "source = Project: Save folder: a label's current save "
                               "of frames (his footage, in display colour)."}),
                "project_matte": ([NO_MATTE] + project_names(), {
                    "default": NO_MATTE,
                    "tooltip": "source = Project: Save folder: his matte (white on "
                               "black), for example 'body silhouette' or 'matte'. "
                               "None: the parts model finds him."}),
                "around_him": (AROUND, {
                    "default": AROUND[0],
                    "tooltip": "What the model sees round him. Grey needs a matte."}),
                "crop": (CROPS, {
                    "default": CROPS[0],
                    "tooltip": "Steady: one box round him for the whole clip, so the "
                               "detail does not flicker. Follow: the box moves with "
                               "him at one size. Whole frame: no crop (he is small)."}),
                "margin": ("FLOAT", {"default": 0.12, "min": 0.0, "max": 1.0, "step": 0.01,
                                     "tooltip": "Room round his matte, as a share of "
                                                "his size."}),
                "axes": (AXES, {
                    "default": AXES_AUTO,
                    "tooltip": "Which way the model's normal axes point. Auto measures "
                               "it from his outline; the report says what it found, "
                               "and the same words lock it here."}),
                "steady_frames": ("INT", {
                    "default": 2, "min": 0, "max": 8,
                    "tooltip": "Calms flicker: each frame is averaged with this many "
                               "frames each side, only where the footage itself has "
                               "not changed. 0 = off."}),
                "steady_tolerance": ("FLOAT", {
                    "default": 0.04, "min": 0.005, "max": 0.5, "step": 0.005,
                    "tooltip": "How much the footage may change at a pixel and still "
                               "count as the same (0..1 brightness). Higher = steadier, "
                               "but moving parts may smear."}),
                "frames_per_batch": ("INT", {"default": 4, "min": 1, "max": 64}),
                "first_frame": ("INT", {"default": 1, "min": 1, "max": 100000}),
                "frame_count": ("INT", {"default": 0, "min": 0, "max": 100000,
                                        "tooltip": "0 = all"}),
                "free_vram_after": ("BOOLEAN", {"default": True}),
                # v5: last, so saved workflows keep their widget order
                "frames_folder": ("STRING", {"default": "", "tooltip":
                    "v5. source = Folder of frames: the folder of his footage "
                    "frames as PNG (display colour, not linear), read in name "
                    "order. Shift + right-click the folder in Explorer, Copy as "
                    "path, paste here (the quotes are fine)."}),
                "matte_folder": ("STRING", {"default": "", "tooltip":
                    "v5. source = Folder of frames, optional: a folder of his "
                    "matte frames as PNG (white on black), one per frame. Empty: "
                    "the parts model finds him."}),
            },
            "optional": {
                "normal_model": ("SAPIENS2_MODEL", {
                    "tooltip": "Sapiens2 Loader with a normal checkpoint "
                               "(for example sapiens2_1b_normal)."}),
                "parts_model": ("SAPIENS2_MODEL", {
                    "tooltip": "Sapiens2 Loader with a seg checkpoint "
                               "(for example sapiens2_1b_seg)."}),
                "images": ("IMAGE", {"tooltip": "source = images: his frames, "
                                                "display colour (not linear EXR)."}),
                "mask": ("MASK", {"tooltip": "source = images: his matte."}),
            },
        }

    def run(self, source, actor_card, project_frames, project_matte, around_him, crop, margin, axes, steady_frames,
            steady_tolerance, frames_per_batch, first_frame, frame_count, free_vram_after,
            frames_folder="", matte_folder="",
            normal_model=None, parts_model=None, images=None, mask=None):
        import torch
        import comfy.utils as cu
        t0 = time.time()
        if normal_model is None and parts_model is None:
            raise RuntimeError("Wire at least one Sapiens2 Loader: normal_model (a "
                               "normal checkpoint) and/or parts_model (a seg checkpoint)")
        npatch = ppatch = None
        if normal_model is not None:
            npatch, task = _sapiens_task(normal_model)
            if task != "normal":
                raise RuntimeError("normal_model has a '%s' checkpoint; it needs a "
                                   "normal one (sapiens2_..._normal)" % task)
        if parts_model is not None:
            ppatch, task = _sapiens_task(parts_model)
            if task != "seg":
                raise RuntimeError("parts_model has a '%s' checkpoint; it needs a "
                                   "seg one (sapiens2_..._seg)" % task)
        notes = []
        if source == SOURCES[0]:
            nums, frames, mattes = _card_source(actor_card, first_frame, frame_count)
            label = actor_card
        elif source == SOURCES[2]:
            nums, frames, mattes = _project_source(project_frames, project_matte,
                                                   first_frame, frame_count)
            label = project_frames
        elif source == SOURCES[3]:
            # v5: any folder of PNG frames, and optionally a matte folder
            fdir = _png_folder(frames_folder, "frames_folder")
            mdir = _png_folder(matte_folder, "matte_folder") if _clean_folder(matte_folder) else None
            nums, frames, mattes = _folder_source(fdir, mdir, first_frame, frame_count,
                                                  os.path.basename(fdir))
            label = os.path.basename(fdir)
        else:
            if images is None:
                raise RuntimeError("source = images needs the images input wired")
            nums, frames, mattes = _image_source(images, mask, first_frame, frame_count)
            label = "images"
            if mask is None and ppatch is None:
                notes.append("no mask wired: the whole frame is used and the normals "
                             "are not cut to him")
        H, W = frames[0].shape[:2]
        for f in frames:
            if f.shape[:2] != (H, W):
                raise RuntimeError("the frames are not all one size")
        have_matte = mattes[0] is not None
        # v3: no matte, but the parts model can find him: one pass over the
        # whole frame first, so the crop lands on him
        if not have_matte and ppatch is not None and crop != CROPS[2]:
            whole = plan_boxes([None] * len(frames), CROPS[2], 0.0, W, H)
            with plain_attention([ppatch]):
                _, found = run_models(frames, whole, None, ppatch, int(frames_per_batch),
                                      False, 0, 0.04, None)
            mattes = [(f > 0).astype(np.float32) for f in found]
            have_matte = True
            notes.append("no matte: the parts model found him first (one extra pass)")
        grey = around_him == AROUND[0] and have_matte
        if around_him == AROUND[0] and not have_matte:
            notes.append("grey needs a matte; the frames went in as filmed")
        if grey:
            frames = [f * m[..., None] + 0.5 * (1 - m[..., None]) for f, m in zip(frames, mattes)]
        valid = [(m > 0.5) for m in mattes] if have_matte else None
        mboxes = [matte_box(m) for m in mattes] if have_matte else [None] * len(frames)
        empty = [nums[i] for i, b in enumerate(mboxes) if b is None] if have_matte else []
        boxes = plan_boxes(mboxes, crop, margin, W, H)

        pbar = cu.ProgressBar(len(frames) * ((npatch is not None) + (ppatch is not None)))
        with plain_attention([npatch, ppatch]) as pa:
            raw, parts = run_models(frames, boxes, npatch, ppatch, int(frames_per_batch),
                                    grey, int(steady_frames), float(steady_tolerance), pbar)
        freed = _free([npatch, ppatch]) if free_vram_after else "kept loaded"

        # where he is: his matte, else the model's own idea of a person
        if valid is None and parts is not None:
            valid = [p > 0 for p in parts]
            notes.append("cut to him by the parts model (no matte)")

        # axes
        axes_used, axes_note = None, ""
        if raw is not None:
            if axes == AXES_AUTO:
                if valid is None:
                    axes_used = AXES_FIXED[AXES[1]]
                    axes_note = "auto needs a matte or the parts model; used '%s'" % AXES[1]
                else:
                    pick = [i for i in range(len(raw)) if valid[i].sum() > 500]
                    step = max(1, len(pick) // 8)
                    samples = []
                    for i in pick[::step][:8]:
                        s = max(1, int(round(max(H, W) / 1024.0)))
                        samples.append((raw[i][::s, ::s], valid[i][::s, ::s]))
                    a, sc, sc2, det = measure_axes(samples)
                    if a is None:
                        axes_used = AXES_FIXED[AXES[1]]
                        axes_note = "auto could not measure (%s); used '%s'" % (det, AXES[1])
                    else:
                        axes_used = a
                        sure = "clear" if sc - sc2 > 0.15 else "NOT clear, check the picture"
                        axes_note = "measured: %s (%s; %s)" % (describe_axes(a), det, sure)
            else:
                axes_used = AXES_FIXED[axes]
                axes_note = "set by hand: %s" % describe_axes(axes_used)

        n_out, p_out, id_out, cover = [], [], [], []
        for i, num in enumerate(nums):
            v = valid[i] if valid is not None else np.ones((H, W), bool)
            if raw is not None:
                nn = apply_axes(raw[i], axes_used)
                ok = v & (np.abs(raw[i]).sum(-1) > 0)
                pk = np.clip((nn + 1.0) * 0.5, 0.0, 1.0)
                pk[~ok] = 0.0
                n_out.append(torch.from_numpy(pk.astype(np.float32)))
            if parts is not None:
                ids = parts[i].copy()
                if valid is not None and have_matte:
                    ids[~v] = 0
                p_out.append(torch.from_numpy(colour_parts(ids).astype(np.float32) / 255.0))
                g = ids.astype(np.float32) / 255.0
                id_out.append(torch.from_numpy(np.repeat(g[..., None], 3, -1)))
                if have_matte and v.sum() > 0:
                    cover.append(float((parts[i][v] > 0).mean()))

        blank = torch.zeros((len(nums), H, W, 3))
        normals_t = torch.stack(n_out) if n_out else blank
        parts_t = torch.stack(p_out) if p_out else blank
        ids_t = torch.stack(id_out) if id_out else blank
        matte_t = torch.from_numpy(np.stack([v.astype(np.float32) for v in valid])) \
            if valid is not None else torch.ones((len(nums), H, W))

        b0 = boxes[0]
        lines = [
            "%s, %.0f s, %d frames (%d to %d), %dx%d" % (
                SAPIENS_VERSION, time.time() - t0, len(nums), nums[0], nums[-1], W, H),
            "source: %s; around him: %s" % (label, "grey" if grey else "as filmed"),
            "attention: %s; ran on %s" % (pa.was, getattr(npatch or ppatch, "load_device", "?")),
            "crop: %s; model input %dx%d from a %dx%d box (%.2fx)" % (
                crop, MODEL_W, MODEL_H, b0[2] - b0[0], b0[3] - b0[1],
                MODEL_H / float(b0[3] - b0[1])),
            "steady: %s" % ("%d frames each side, tolerance %.3f" % (steady_frames, steady_tolerance)
                            if steady_frames > 0 else "off"),
        ]
        if raw is not None:
            lines.append("normals: On-Set packing (x right, y up, z to camera); axes %s"
                         % axes_note)
        if parts is not None:
            seen = sorted({int(c) for p in parts for c in np.unique(p)} - {0})
            lines.append("parts found: %s" % ", ".join(PART_NAMES[c] for c in seen))
            if cover:
                lines.append("his matte covered by parts: %.0f%% median"
                             % (100 * float(np.median(cover))))
        if empty:
            lines.append("no matte on frames: %s" % ", ".join(str(e) for e in empty[:20]))
        lines.append("VRAM: %s" % freed)
        for nt in notes:
            lines.append("NOTE: " + nt)
        lines.append("outputs: wire normals, parts, parts_id and matte into the node that saves your frames")
        report = "\n".join(lines)

        print("[On-Set Studio] sapiens2:\n" + report, flush=True)
        return {"ui": {"text": [report]},
                "result": (normals_t, parts_t, ids_t, matte_t, report)}


print("[On-Set Studio] %s ready" % SAPIENS_VERSION, flush=True)
