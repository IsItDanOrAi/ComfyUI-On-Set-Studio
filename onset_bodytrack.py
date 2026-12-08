# On-Set Studio -- BODY TRACK (bodytrack-v7).
#
# 2026-10-27: the actor card is a flat cut-out, so where he touches the
# ground and how he blocks the sun are wrong whenever the camera angle on set
# differs from the virtual one (his back leg "on the ground behind" floats on
# the card). The fix belongs at the source: a 3D body that matches his pose,
# placed under the solved camera, casting the shadows and taking the light,
# while the card stays only for what the camera sees.
#
# STEP 1 (this file): prove that SAM 3D Body (Meta, built into ComfyUI core
# since 2026-08-23, comfy_extras/nodes_sam3d_body.py) can track his crouch.
# Nothing is installed: it uses ComfyUI's own model code and its model file
# (models/detection/sam_3d_body_dinov3_bf16.safetensors,
# loaded by ComfyUI's own "Load SAM3D Body Model" node).
#
# Why his first try "had it standing in random locations": ComfyUI's Predict
# node, with nothing wired to its bboxes input, uses the WHOLE FRAME as the
# person's box (gear racks, curtain and all), and guesses the lens (about 53
# degrees). This node gives it what On-Set already knows:
#   - his MATTE, from the Actor card's plate cache: a tight box on every
#     frame, and the matte itself as a mask prompt (the model has a mask path,
#     ComfyUI uses it for SAM3 tracking);
#   - the LENS: the camera solve's horizontal field of view (fovH), so its
#     depth and size agree with On-Set's camera;
#   - optionally only HIM: his cut-out on flat grey, with the set gone.
#
# Writes <output>/on_set_studio/body_tracks/<name>/ :
#   track.npz   per frame: vertices, 3D and 2D joints (MHR70 layout), camera
#               translation and focal, the model's pose parameters (for the
#               hand-fix step), and the mesh faces once
#   track.json  what was used (lens, frames, boxes, matte) and a summary
# Coordinates are SAM 3D Body's camera space: x right, y DOWN, z forward
# (OpenCV), metres; a joint projects as (x * f / z + W/2, y * f / z + H/2).
# On-Set's loader (step 3) turns that into stage space with the solved camera.
#
# Uses ComfyUI internals (run_batched_frames and friends) so the mask can be
# passed; if a ComfyUI update moves them, the node says so instead of
# guessing.

import json
import math
import os
import re
import time

import numpy as np
import torch
from PIL import Image

BODYTRACK_VERSION = "bodytrack-v7"
# v7 (2026-11-27): comments and two report lines only (the report no longer
# assumes the actor kneels). No other change.
# v6 (2026-10-31, stage 2: one card and one stand-in body per person):
# the editor's routes for a person. /bodytrack/person gives, per card frame,
# where that person's feet touch (worked out from their own SAM 3 matte, the
# way the bake does it for the whole matte), their lowest point, and their
# skeleton's head, shoulders and hips (from their tracked joints), so the
# person's card stands at their own floor spot. /bodytrack/matte gives the
# matte itself, bit-packed, for On-Set to cut the card to that person. The
# list also says which tracks are people of one card (group, person, matte).
# v5 (2026-10-31: two actors on one card, "the SAM3D mesh fighting
# between both characters"): the card's matte held BOTH people, so the box
# and mask SAM 3D Body got covered both and it fitted one body between
# them. Learned from RGB MoCap (toyxyz): find the people first, then
# reconstruct each one on its own. ComfyUI's own SAM 3 tracks them:
#   On-Set Studio -- Card Frames  ->  Run SAM3 Video Track ("person")
#   ->  track_data on this node.
# Each person's matte is then the card's matte AND that person's SAM 3 mask;
# everything after that (box, mask prompt, lens, plain attention, smoothing,
# saving) runs exactly as for one person, once per person, and each person
# is saved as its own track: <name>_p0, <name>_p1 (SAM 3's own numbers, as
# its preview draws them), with that person's matte beside it for the card.
# RGB MoCap's identity rules, kept conservative:
#   - a swap of two people between two frames is only undone when the
#     swapped pairing fits the previous frame's boxes much better (by 0.3
#     of box overlap) than the kept one;
#   - frames where a person's box overlaps another's by more than 15% are
#     listed (the model's answer there is less certain);
#   - a "person" seen on too few frames (a ghost) is dropped.
# Without track_data the node does exactly what v4 did.
# v4 (2026-10-27): GET /on-set-studio/bodytrack/joints?name= serves the
# 70 joints per frame (float32, camera space, metres, camera translation
# added, MHR70 order: 11/12 left/right knee, 13/14 left/right ankle) for
# On-Set's foot planting (editor-v374). Nothing else changes.
# v3 (2026-10-27): On-Set loads the track (editor-v373, the stand-in
# body). Routes for the editor (the browser cannot read files):
#   GET /on-set-studio/bodytrack/list            the saved tracks
#   GET /on-set-studio/bodytrack/meta?name=      frames (Actor card frame
#                                                numbers), valid, counts, lens
#   GET /on-set-studio/bodytrack/verts?name=     float32 little-endian,
#                                                frames x vertices x 3, camera
#                                                space in metres, with the
#                                                camera translation added
#   GET /on-set-studio/bodytrack/faces?name=     uint32 triangles
#   GET /on-set-studio/bodytrack/joints?name=    (v4) see above
# The saved track now records the Actor card frame of every row
# ("card_frame"); tracks saved by v1/v2 work it out from their settings.
# v2 (2026-10-27, first real run: a standing default body, 1.71 m tall,
# 1.29 m from the camera, the same as ComfyUI's own SAM 3D Body nodes gave
# on every clip). The cause found in ComfyUI's code: ComfyUI launched with
# --use-ck-attention, which swaps EVERY model's attention for Comfy Kitchen's
# INT8 attention. SAM 3D Body asks not to get low-precision attention
# (low_precision_attention=False, in its DINOv3 backbone and its decoder),
# but the INT8 path only honours that for float32 tensors, and SAM 3D Body
# runs in bf16. INT8 attention wrecks a ViT's features (they have
# a few huge outlier values), so the decoder sees nothing and returns its
# starting pose. While this node runs, those two places use plain PyTorch
# attention; everything is put back afterwards, so the other models keep
# Comfy Kitchen.

try:
    import folder_paths

    _BASE = folder_paths.get_output_directory()
except Exception:
    _BASE = os.path.dirname(os.path.abspath(__file__))
# the same folder nodes.py bakes plates into (kept in step by hand: importing
# nodes.py from here would be circular)
_PLATE_DIR = os.path.join(_BASE, "on_set_studio", "plate_cache")
_TRACK_DIR = os.path.join(_BASE, "on_set_studio", "body_tracks")

BACKGROUNDS = ["grey (only him, set removed)", "plate (images input)"]

# MHR70 joint names the report and later steps use (from ComfyUI's
# OPENPOSE18_TO_MHR70 table, comfy_extras/sam3d_body/export/glb_shared.py)
MHR70_NAMES = {
    0: "nose", 5: "left shoulder", 6: "right shoulder", 7: "left elbow",
    8: "right elbow", 9: "left hip", 10: "right hip", 11: "left knee",
    12: "right knee", 13: "left ankle", 14: "right ankle", 41: "right wrist",
    62: "left wrist", 69: "neck",
}


def _slug(name):
    s = re.sub(r"[^A-Za-z0-9 _-]", "", str(name or "")).strip()
    s = re.sub(r"\s+", "_", s)
    return s[:80] or "untitled"


def plate_names():
    out = []
    if os.path.isdir(_PLATE_DIR):
        for slug in sorted(os.listdir(_PLATE_DIR)):
            if os.path.isfile(os.path.join(_PLATE_DIR, slug, "manifest.json")):
                out.append(slug)
    return out or ["(no plate caches yet)"]


def _card_frames(slug):
    pdir = os.path.join(_PLATE_DIR, _slug(slug))
    if not os.path.isdir(pdir):
        raise RuntimeError("No plate cache named '%s' in %s" % (slug, _PLATE_DIR))
    files = sorted(f for f in os.listdir(pdir) if re.match(r"frame_\d+\.png$", f))
    if not files:
        raise RuntimeError("The plate cache '%s' has no frames" % slug)
    return [os.path.join(pdir, f) for f in files]


def _load_rgba(path):
    im = Image.open(path)
    if im.mode != "RGBA":
        im = im.convert("RGBA")
    return np.asarray(im)


def matte_box(alpha, thresh=0.5, min_px=200):
    """xyxy box of the matte, ignoring specks; None when he is not there.
    alpha: float [H, W] 0..1."""
    m = alpha > thresh
    if int(m.sum()) < min_px:
        return None
    # drop specks: rows and columns need a few matte pixels to count
    rows = np.nonzero(m.sum(axis=1) >= 3)[0]
    cols = np.nonzero(m.sum(axis=0) >= 3)[0]
    if rows.size == 0 or cols.size == 0:
        return None
    return np.array([cols[0], rows[0], cols[-1] + 1, rows[-1] + 1], dtype=np.float32)


def fov_v_from_h(fov_h_deg, w, h):
    """The solve stores the HORIZONTAL field of view; the model wants the
    vertical one."""
    if fov_h_deg <= 0:
        return 0.0
    t = math.tan(math.radians(fov_h_deg) / 2.0) * (h / float(w))
    return math.degrees(2.0 * math.atan(t))


def _core():
    """ComfyUI's SAM 3D Body pieces, or a clear error."""
    try:
        import comfy.model_management as mm
        import comfy.utils as cu
        from comfy_extras.sam3d_body.utils import (
            cam_int_from_fov, run_batched_frames, compute_canonical_colors,
            compute_hand_vert_mask,
        )
        from comfy_extras.nodes_sam3d_body import SAM3DBody_Smooth, SAM3DBody_Render
    except Exception as e:
        raise RuntimeError(
            "This ComfyUI does not have SAM 3D Body built in, or it has moved "
            "(%s: %s). It arrived in ComfyUI core on 2026-08-23; update "
            "ComfyUI, and tell Claude the error if it is already new."
            % (type(e).__name__, e))
    return {"mm": mm, "cu": cu, "cam_int_from_fov": cam_int_from_fov,
            "run": run_batched_frames, "colors": compute_canonical_colors,
            "hand_mask": compute_hand_vert_mask, "Smooth": SAM3DBody_Smooth,
            "Render": SAM3DBody_Render}


def _result(node_output):
    r = getattr(node_output, "result", None)
    if r is None:
        r = getattr(node_output, "args", None)
    return r[0]


class plain_attention:
    """While inside: SAM 3D Body's backbone and decoder use PyTorch's own
    attention, whatever --use-ck-attention or similar flags chose. Records
    what it replaced, for the report."""

    def __init__(self):
        self.saved = []
        self.was = ""

    def __enter__(self):
        try:
            import comfy.ldm.modules.attention as A
            import comfy.image_encoders.dino3 as D
            import comfy.ldm.sam3d_body.model.transformer as T
        except Exception as e:
            self.was = "left alone (%s)" % e
            return self
        plain = A.attention_pytorch
        cur = getattr(A, "optimized_attention", None)
        self.was = getattr(cur, "__name__", str(cur))

        def for_device(device, mask=False, small_input=False):
            return plain

        self.saved = [(D, "optimized_attention_for_device", D.optimized_attention_for_device),
                      (T, "optimized_attention", T.optimized_attention)]
        D.optimized_attention_for_device = for_device
        T.optimized_attention = plain
        return self

    def __exit__(self, *exc):
        for mod, name, val in self.saved:
            setattr(mod, name, val)
        return False


def track(model, card, images=None, fov_h=0.0, first=1, count=0, matte_offset=0,
          use_mask=True, grey_bg=True, hand_refinement=False, smooth=1.0,
          window=7, batch_size=32, core=None, person=None):
    """Run SAM 3D Body on his frames. Returns (pose_data, frames_rgb as
    float [B, H, W, 3] for the preview, info dict)."""
    core = core or _core()
    paths = _card_frames(card)
    i0 = max(1, int(first)) - 1
    n_card = len(paths)
    if images is not None:
        n_img = int(images.shape[0])
        # image frame k pairs with card frame k + matte_offset
        ks = [k for k in range(n_img) if 0 <= k + matte_offset < n_card]
    else:
        n_img = 0
        ks = list(range(n_card))
    ks = [k for k in ks if k >= i0]
    if count and count > 0:
        ks = ks[:int(count)]
    if not ks:
        raise RuntimeError("No frames to track: the card has %d frames, the images input %d, "
                           "first %d, matte offset %d" % (n_card, n_img, first, matte_offset))
    frames, boxes, masks, used, skipped = [], [], [], [], []
    H = W = None
    note = []
    for k in ks:
        ck = k + (matte_offset if images is not None else 0)
        rgba = _load_rgba(paths[ck])
        a = rgba[..., 3].astype(np.float32) / 255.0
        if person is not None:
            # v5: only this person: the card's matte AND their SAM 3 mask
            pm = person.mask(ck, a.shape)
            a = a * pm if pm is not None else a * 0
        if images is not None:
            img = images[k].detach().cpu().numpy()
            h, w = img.shape[:2]
            if a.shape != (h, w):
                ca, ci = a.shape[1] / float(a.shape[0]), w / float(h)
                if abs(ca / ci - 1) > 0.01 and not note:
                    note.append("the card (%dx%d) is not the images' shape (%dx%d): the "
                                "matte was stretched to fit; check they are the same shot"
                                % (a.shape[1], a.shape[0], w, h))
                a = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize(
                    (w, h), Image.BILINEAR)).astype(np.float32) / 255.0
            rgb = (np.clip(img[..., :3], 0, 1) * 255.0).astype(np.float32)
        else:
            rgb = rgba[..., :3].astype(np.float32)
            h, w = a.shape
        if grey_bg:
            rgb = rgb * a[..., None] + 128.0 * (1 - a[..., None])
        if H is None:
            H, W = h, w
        elif (h, w) != (H, W):
            raise RuntimeError("frame %d is %dx%d, frame 1 was %dx%d" % (k + 1, w, h, W, H))
        box = matte_box(a)
        if box is None:
            skipped.append(k + 1)
            frames.append(None)
            boxes.append(torch.zeros((0, 4), dtype=torch.float32))
            masks.append(None)
            continue
        used.append(k + 1)
        frames.append(torch.from_numpy(np.ascontiguousarray(rgb.round().clip(0, 255).astype(np.uint8))))
        boxes.append(torch.from_numpy(box)[None])
        masks.append(torch.from_numpy((a > 0.5)[None, :, :, None]))
    if not used:
        raise RuntimeError("His matte is empty on every frame asked for")

    inner = model.model
    fov_v = fov_v_from_h(float(fov_h), W, H)
    cam_int = core["cam_int_from_fov"](int(H), int(W), float(fov_v))
    idx = [i for i, f in enumerate(frames) if f is not None]
    sub_frames = [frames[i] for i in idx]
    sub_boxes = [boxes[i] for i in idx]
    sub_masks = [masks[i] for i in idx] if use_mask else None
    mem = inner.memory_used_forward(min(len(idx), int(batch_size)), bool(hand_refinement))
    core["mm"].load_models_gpu([model], memory_required=mem)
    with plain_attention() as pa:
        out = core["run"](inner, sub_frames, sub_boxes, sub_masks, inner.image_size,
                          "full" if hand_refinement else "body", cam_int=cam_int,
                          pbar=core["cu"].ProgressBar(len(idx)), crops_per_chunk=int(batch_size))
    per_frame = [[] for _ in frames]
    for j, i in enumerate(idx):
        per_frame[i] = out[j]
    pose = {
        "frames": per_frame,
        "faces": inner.head_pose.faces_np(),
        "image_size": (int(H), int(W)),
        "canonical_colors": core["colors"](inner),
        "hand_vert_mask": core["hand_mask"](inner),
    }
    if smooth > 0 and window > 1 and len(idx) > 1:
        pose = _result(core["Smooth"].execute(pose, float(smooth), "savgol", int(window), 30.0))
    # what the model saw, as the preview's background
    bg = np.stack([(f.numpy() if f is not None else np.full((H, W, 3), 128, np.uint8))
                   for f in frames]).astype(np.float32) / 255.0
    preview = torch.from_numpy(bg)
    info = {
        "frames_asked": [k + 1 for k in ks], "frames_tracked": used, "frames_empty": skipped,
        "card_frames": [k + 1 + (matte_offset if images is not None else 0) for k in ks],
        "size": [int(W), int(H)], "fov_h": float(fov_h), "fov_v": round(fov_v, 4),
        "lens": "solve" if fov_h > 0 else "model's own guess (about 53 degrees vertical)",
        "mask": bool(use_mask), "background": "grey" if grey_bg else "plate",
        "hands": bool(hand_refinement), "smooth": [float(smooth), int(window)],
        "card": card, "matte_offset": int(matte_offset), "notes": note,
        "attention": "PyTorch for SAM 3D Body (ComfyUI's choice was %s)" % (pa.was or "?"),
    }
    if person is not None:
        info["person"] = person.describe()
    return pose, preview, info


# ---- v5: several people, from ComfyUI's SAM 3 video track ------------------
def _unpack(packed_row):
    """One bit-packed SAM 3 mask [Hm, Wm/8] (uint8, bit 0 first) -> bool
    [Hm, Wm]. The same bit order as comfy.ldm.sam3.tracker.unpack_masks."""
    a = np.asarray(packed_row, dtype=np.uint8)
    return np.unpackbits(a, axis=-1, bitorder="little").astype(bool)


def _box_of(m, min_px=60):
    """xyxy of a bool mask, None when (nearly) empty."""
    if int(m.sum()) < min_px:
        return None
    rows = np.nonzero(m.any(axis=1))[0]
    cols = np.nonzero(m.any(axis=0))[0]
    return np.array([cols[0], rows[0], cols[-1] + 1, rows[-1] + 1], dtype=np.float64)


def _iou(a, b):
    if a is None or b is None:
        return 0.0
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    i = ix * iy
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i
    return i / u if u > 0 else 0.0


def _overlap_share(a, b):
    """Intersection over the smaller box (RGB MoCap's 'clear' test)."""
    if a is None or b is None:
        return 0.0
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    sa = (a[2] - a[0]) * (a[3] - a[1])
    sb = (b[2] - b[0]) * (b[3] - b[1])
    return ix * iy / max(1.0, min(sa, sb))


def plan_people(packed, swap_margin=0.3, overlap=0.15, min_share=0.05):
    """The people in a SAM 3 track: per frame, which SAM 3 object each person
    is (undoing clear identity swaps), their boxes (mask pixels), the frames
    they overlap someone, and which objects are ghosts.
    packed: uint8 [N, K, Hm, Wm/8]. Returns a dict."""
    import itertools
    N, K = int(packed.shape[0]), int(packed.shape[1])
    boxes = [[_box_of(_unpack(packed[f, k])) for k in range(K)] for f in range(N)]
    # perm[f][p] = the SAM 3 object person p is on frame f
    perm = [list(range(K))]
    swaps = []
    for f in range(1, N):
        prev = [boxes[f - 1][perm[-1][p]] for p in range(K)]
        cur = boxes[f]
        best, keep = None, None
        if K <= 5:
            for cand in itertools.permutations(range(K)):
                score = sum(_iou(prev[p], cur[cand[p]]) for p in range(K))
                if list(cand) == perm[-1]:
                    keep = score
                if best is None or score > best[0]:
                    best = (score, list(cand))
        if best is not None and keep is not None and best[1] != perm[-1] and best[0] > keep + swap_margin:
            perm.append(best[1])
            swaps.append(f)
        else:
            perm.append(list(perm[-1]))
    pboxes = [[boxes[f][perm[f][p]] for f in range(N)] for p in range(K)]
    seen = [sum(1 for b in pboxes[p] if b is not None) for p in range(K)]
    ghosts = [p for p in range(K) if seen[p] < max(5, min_share * N)]
    over = {p: [] for p in range(K)}
    for f in range(N):
        for p in range(K):
            for q in range(K):
                if q != p and _overlap_share(pboxes[p][f], pboxes[q][f]) > overlap:
                    over[p].append(f)
                    break
    return {"N": N, "K": K, "perm": perm, "swaps": swaps, "boxes": pboxes,
            "seen": seen, "ghosts": ghosts, "overlap": over}


class PersonMasks:
    """One person's SAM 3 masks, at any size, for card frame k (0-based)."""

    def __init__(self, packed, plan, p):
        self.packed = packed
        self.plan = plan
        self.p = p

    def mask(self, k, shape):
        if k < 0 or k >= self.plan["N"]:
            return None
        obj = self.plan["perm"][k][self.p]
        m = _unpack(self.packed[k, obj])
        if not m.any():
            return None
        H, W = shape
        if m.shape != (H, W):
            m = np.asarray(Image.fromarray(m.astype(np.uint8) * 255).resize(
                (W, H), Image.BILINEAR)) > 127
        return m.astype(np.float32)

    def describe(self):
        pl = self.plan
        return {"sam3_object": self.p, "frames_seen": pl["seen"][self.p], "of": pl["N"],
                "overlap_frames": [f + 1 for f in pl["overlap"][self.p]],
                "swaps_undone": [f + 1 for f in pl["swaps"]]}


def packed_from(track_data):
    """SAM 3's packed masks as numpy uint8 [N, K, Hm, Wm/8], or an error."""
    if not isinstance(track_data, dict) or track_data.get("packed_masks") is None:
        raise RuntimeError("The SAM 3 track found nobody (its track_data is empty): check "
                           "Run SAM3 Video Track's text ('person') and detection_threshold")
    pk = track_data["packed_masks"]
    pk = pk.detach().cpu().numpy() if hasattr(pk, "detach") else np.asarray(pk)
    if pk.dtype != np.uint8 or pk.ndim != 4:
        raise RuntimeError("Unexpected SAM 3 track data (%s %s); ComfyUI may have changed it"
                           % (pk.dtype, pk.shape))
    return pk


def save_person_matte(d, person, n_card, shape, long_edge=1024):
    """The person's matte for every card frame, small and bit-packed, for
    On-Set to split the Actor card: matte.npz (frames x H x W/8, bit 0 first,
    1-based card frame f is row f-1)."""
    H, W = shape
    s = min(1.0, float(long_edge) / max(H, W))
    h, w = max(1, int(round(H * s))), max(1, int(round(W * s)))
    rows = []
    for k in range(n_card):
        m = person.mask(k, (h, w))
        m = np.zeros((h, w), bool) if m is None else (m > 0.5)
        rows.append(np.packbits(m, axis=-1, bitorder="little"))
    np.savez_compressed(os.path.join(d, "matte.npz"), packed=np.stack(rows),
                        size=np.array([w, h], np.int32))


class OnSetStudioCardFrames:
    """v5: the Actor card's frames as pictures (for SAM 3 to find the people)."""

    CATEGORY = "On-Set Studio"
    FUNCTION = "run"
    RETURN_TYPES = ("IMAGE", "MASK", "INT")
    RETURN_NAMES = ("images", "matte", "frame_count")

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "actor_card": (plate_names(), {"tooltip": "The plate cache your Actor card uses."}),
            "max_size": ("INT", {"default": 1024, "min": 256, "max": 4096, "step": 32,
                                 "tooltip": "Longest side of the pictures. SAM 3 works at about "
                                            "1000 pixels, so bigger only costs memory."}),
            "background": (["grey (only the people)", "black"], {"default": "grey (only the people)"}),
        }}

    def run(self, actor_card, max_size, background):
        paths = _card_frames(actor_card)
        rgba0 = _load_rgba(paths[0])
        H, W = rgba0.shape[:2]
        s = min(1.0, float(max_size) / max(H, W))
        h, w = max(2, int(round(H * s))), max(2, int(round(W * s)))
        grey = 0.5 if background.startswith("grey") else 0.0
        imgs, mats = [], []
        for p in paths:
            im = Image.open(p).convert("RGBA")
            if (w, h) != im.size:
                im = im.resize((w, h), Image.BILINEAR)
            a = np.asarray(im).astype(np.float32) / 255.0
            al = a[..., 3:4]
            imgs.append(a[..., :3] * al + grey * (1 - al))
            mats.append(al[..., 0])
        return (torch.from_numpy(np.stack(imgs)), torch.from_numpy(np.stack(mats)), len(paths))


def summarise(pose, info):
    """Plain numbers a person can judge the track by."""
    lines = []
    fr = [f[0] for f in pose["frames"] if f]
    if not fr:
        return "nothing tracked"
    z = np.array([float(np.asarray(p["pred_cam_t"])[2]) for p in fr])
    focal = np.array([float(np.asarray(p["focal_length"]).reshape(-1)[0]) for p in fr])
    heights, knee_gap = [], []
    for p in fr:
        v = np.asarray(p["pred_vertices"], dtype=np.float32)
        heights.append(float(v[:, 1].max() - v[:, 1].min()))
        k = np.asarray(p["pred_keypoints_3d"], dtype=np.float32)
        # y is DOWN: the lowest point has the largest y
        low = float(v[:, 1].max())
        knee_gap.append([low - float(k[11, 1]), low - float(k[12, 1])])
    kg = np.array(knee_gap)
    lines.append("tracked %d of %d frames%s" % (
        len(info["frames_tracked"]), len(info["frames_asked"]),
        (" (no matte on frames %s)" % _ranges(info["frames_empty"])) if info["frames_empty"] else ""))
    lines.append("lens: %s%s" % (info["lens"], (", fovH %.2f = fovV %.2f degrees" % (
        info["fov_h"], info["fov_v"])) if info["fov_h"] > 0 else ""))
    lines.append("attention: %s" % info.get("attention", "?"))
    lines.append("focal %.0f px; distance to camera %.2f m (from %.2f to %.2f)" % (
        float(np.median(focal)), float(np.median(z)), float(z.min()), float(z.max())))
    lines.append("body height in its pose: %.2f m median (a crouch or kneel is well under standing height)"
                 % float(np.median(heights)))
    lines.append("knees above his lowest point (0 = on the ground): left %.2f m, right %.2f m "
                 "(median); a knee on the ground should be near 0" % (
                     float(np.median(kg[:, 0])), float(np.median(kg[:, 1]))))
    for n in info["notes"]:
        lines.append("NOTE: " + n)
    pi = info.get("person")
    if pi:
        lines.append("person %d (SAM 3's number): seen on %d of %d card frames" % (
            pi["sam3_object"], pi["frames_seen"], pi["of"]))
        if pi["overlap_frames"]:
            lines.append("overlaps someone on frames %s (less certain there)"
                         % _ranges(pi["overlap_frames"]))
    return "\n".join(lines)


def _ranges(nums):
    if not nums:
        return ""
    out, a, b = [], nums[0], nums[0]
    for n in nums[1:]:
        if n == b + 1:
            b = n
            continue
        out.append(str(a) if a == b else "%d-%d" % (a, b))
        a = b = n
    out.append(str(a) if a == b else "%d-%d" % (a, b))
    return ", ".join(out)


def save_track(pose, info, name):
    d = os.path.join(_TRACK_DIR, _slug(name))
    os.makedirs(d, exist_ok=True)
    frames = pose["frames"]
    B = len(frames)
    valid = np.array([bool(f) for f in frames])
    first = next(f[0] for f in frames if f)

    def stack(key, dtype=np.float32):
        ref = np.asarray(first[key], dtype=dtype)
        out = np.zeros((B,) + ref.shape, dtype=dtype)
        for i, f in enumerate(frames):
            if f and f[0].get(key) is not None:
                out[i] = np.asarray(f[0][key], dtype=dtype)
        return out

    arrays = {
        "valid": valid,
        "frame": np.array(info["frames_asked"], dtype=np.int32),
        "card_frame": np.array(info["card_frames"], dtype=np.int32),
        "vertices": stack("pred_vertices").astype(np.float16),
        "keypoints_3d": stack("pred_keypoints_3d"),
        "keypoints_2d": stack("pred_keypoints_2d"),
        "cam_t": stack("pred_cam_t"),
        "focal": stack("focal_length").reshape(B, -1)[:, :1],
        "bbox": stack("bbox"),
        "faces": np.asarray(pose["faces"], dtype=np.int32),
    }
    for key in ("global_rot", "body_pose_params", "hand_pose_params", "scale_params",
                "shape_params", "expr_params", "mhr_model_params"):
        if first.get(key) is not None:
            arrays[key] = stack(key)
    np.savez_compressed(os.path.join(d, "track.npz"), **arrays)
    meta = dict(info)
    meta.update({
        "version": BODYTRACK_VERSION, "saved": time.strftime("%Y-%m-%d %H:%M:%S"),
        "space": "SAM 3D Body camera space: x right, y down, z forward, metres",
        "joints": "MHR70; names for the main ones in joint_names",
        "joint_names": {str(k): v for k, v in MHR70_NAMES.items()},
        "summary": summarise(pose, info),
    })
    with open(os.path.join(d, "track.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    return d


class OnSetStudioBodyTrack:
    """Track his body in 3D from the Actor card's matte (SAM 3D Body)."""

    CATEGORY = "On-Set Studio"
    FUNCTION = "run"
    RETURN_TYPES = ("IMAGE", "MHR_POSE_DATA", "STRING")
    RETURN_NAMES = ("preview", "mhr_pose_data", "report")
    OUTPUT_NODE = True

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "sam3d_body_model": ("SAM3D_BODY_MODEL", {
                    "tooltip": "From ComfyUI's 'Load SAM3D Body Model' node "
                               "(sam_3d_body_dinov3_bf16)."}),
                "actor_card": (plate_names(), {
                    "tooltip": "The plate cache your Actor card uses: his cut-out "
                               "frames. Its alpha gives the box and mask."}),
                "fov_h": ("FLOAT", {
                    "default": 0.0, "min": 0.0, "max": 170.0, "step": 0.01,
                    "tooltip": "The camera solve's horizontal field of view in "
                               "degrees (fovH). 0 = the model guesses."}),
                "background": (BACKGROUNDS, {
                    "default": BACKGROUNDS[0],
                    "tooltip": "What the model sees around him. Grey removes the set; "
                               "plate uses the images input."}),
                "use_matte_as_mask": ("BOOLEAN", {"default": True}),
                "hand_refinement": ("BOOLEAN", {
                    "default": False,
                    "tooltip": "Slower; hands do not matter for shadows."}),
                "smoothing": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 1.0, "step": 0.05}),
                "smoothing_window": ("INT", {"default": 7, "min": 1, "max": 51, "step": 2}),
                "first_frame": ("INT", {"default": 1, "min": 1, "max": 100000}),
                "frame_count": ("INT", {"default": 0, "min": 0, "max": 100000,
                                        "tooltip": "0 = all"}),
                "name": ("STRING", {"default": "", "tooltip":
                                    "Folder name under on_set_studio/body_tracks. "
                                    "Empty = the card's name."}),
            },
            "optional": {
                "images": ("IMAGE", {"tooltip": "The plate (camera clip), only "
                                                "for background = plate."}),
                "matte_offset": ("INT", {"default": 0, "min": -100000, "max": 100000,
                                         "tooltip": "Image frame k uses card frame k + "
                                                    "this, when the two do not start "
                                                    "on the same frame."}),
                # v5: several people
                "track_data": ("SAM3_TRACK_DATA", {
                    "tooltip": "Several people on the card: wire Card Frames -> Run SAM3 "
                               "Video Track (text 'person') -> here. Each person is "
                               "tracked on their own and saved as <name>_p0, _p1 ..."}),
                "people": ("STRING", {"default": "", "tooltip":
                                      "Which people (SAM 3's numbers, as its preview shows "
                                      "them), e.g. '0' or '0,1'. Empty = everyone."}),
            },
        }

    def run(self, sam3d_body_model, actor_card, fov_h, background, use_matte_as_mask,
            hand_refinement, smoothing, smoothing_window, first_frame, frame_count, name,
            images=None, matte_offset=0, track_data=None, people=""):
        core = _core()
        use_plate = background == BACKGROUNDS[1]
        if use_plate and images is None:
            raise RuntimeError("background = plate needs the images input wired "
                               "(the camera clip)")
        if track_data is not None:
            return self.run_people(core, sam3d_body_model, actor_card, fov_h, use_plate,
                                   use_matte_as_mask, hand_refinement, smoothing,
                                   smoothing_window, first_frame, frame_count, name,
                                   images, matte_offset, track_data, people)
        t0 = time.time()
        pose, bg, info = track(
            sam3d_body_model, actor_card, images if use_plate else None, fov_h,
            first_frame, frame_count, int(matte_offset), bool(use_matte_as_mask),
            not use_plate, bool(hand_refinement), float(smoothing), int(smoothing_window),
            core=core)
        if use_plate:
            ks = [f - 1 for f in info["frames_asked"]]
            bg = images[ks].float().cpu()
        prev = _result(core["Render"].execute(
            pose, background=bg, width=0, height=0, camera_info=None,
            render_style={"render_style": "mesh", "opacity": 0.6}))
        d = save_track(pose, info, name or actor_card)
        report = "%s, %.0f s\n%s\nsaved: %s" % (
            BODYTRACK_VERSION, time.time() - t0, summarise(pose, info), d)
        print("[On-Set Studio] body track:\n" + report, flush=True)
        return {"ui": {"text": [report]}, "result": (prev, pose, report)}

    def run_people(self, core, model, actor_card, fov_h, use_plate, use_mask, hands,
                   smoothing, window, first_frame, frame_count, name, images, matte_offset,
                   track_data, people):
        t0 = time.time()
        packed = packed_from(track_data)
        n_card = len(_card_frames(actor_card))
        if packed.shape[0] != n_card:
            raise RuntimeError(
                "The SAM 3 track has %d frames but the card '%s' has %d: run SAM 3 on "
                "On-Set Studio -- Card Frames of this same card" % (packed.shape[0], actor_card, n_card))
        plan = plan_people(packed)
        want = [int(t) for t in str(people or "").replace(" ", "").split(",") if t.strip().isdigit()]
        chosen = [p for p in range(plan["K"]) if (not want or p in want) and p not in plan["ghosts"]]
        if not chosen:
            raise RuntimeError("No one to track: SAM 3 found %d object(s); ghosts (too few "
                               "frames): %s; asked for: %s" % (plan["K"], plan["ghosts"], people or "all"))
        shape = _load_rgba(_card_frames(actor_card)[0]).shape[:2]
        previews, poses, reports = [], [], []
        base = name or actor_card
        for p in chosen:
            pm = PersonMasks(packed, plan, p)
            pose, bg, info = track(
                model, actor_card, images if use_plate else None, fov_h, first_frame,
                frame_count, int(matte_offset), bool(use_mask), not use_plate, bool(hands),
                float(smoothing), int(window), core=core, person=pm)
            if use_plate:
                ks = [f - 1 for f in info["frames_asked"]]
                bg = images[ks].float().cpu()
            prev = _result(core["Render"].execute(
                pose, background=bg, width=0, height=0, camera_info=None,
                render_style={"render_style": "mesh", "opacity": 0.6}))
            info["group"] = _slug(base)
            d = save_track(pose, info, "%s_p%d" % (base, p))
            save_person_matte(d, pm, n_card, shape)
            previews.append(prev)
            poses.append(pose)
            reports.append("--- person %d -> %s\n%s" % (p, d, summarise(pose, info)))
        head = ["%s, %.0f s, %d people from SAM 3 (%d objects)" % (
            BODYTRACK_VERSION, time.time() - t0, len(chosen), plan["K"])]
        if plan["ghosts"]:
            head.append("left out (seen on too few frames): %s" % ", ".join(str(g) for g in plan["ghosts"]))
        if plan["swaps"]:
            head.append("identity swaps undone on frames: %s" % _ranges([f + 1 for f in plan["swaps"]]))
        report = "\n".join(head + reports)
        print("[On-Set Studio] body track:\n" + report, flush=True)
        prev = torch.cat(previews, dim=0) if len(previews) > 1 else previews[0]
        return {"ui": {"text": [report]}, "result": (prev, poses[0], report)}


# ---- v3: the editor's routes ------------------------------------------------
def track_names():
    out = []
    if os.path.isdir(_TRACK_DIR):
        for n in sorted(os.listdir(_TRACK_DIR)):
            if os.path.isfile(os.path.join(_TRACK_DIR, n, "track.npz")):
                out.append(n)
    return out


def _track_dir(name):
    d = os.path.join(_TRACK_DIR, _slug(name))
    if not os.path.isfile(os.path.join(d, "track.npz")):
        raise FileNotFoundError("no body track named '%s'" % name)
    return d


def _track_meta_file(d):
    try:
        with open(os.path.join(d, "track.json"), "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def track_list():
    out = []
    for n in track_names():
        d = os.path.join(_TRACK_DIR, n)
        m = _track_meta_file(d)
        per = m.get("person") or {}
        out.append({
            "name": n, "card": m.get("card", ""), "frames": len(m.get("frames_asked", [])),
            "fov_h": m.get("fov_h", 0), "saved": m.get("saved", ""),
            "version": m.get("version", ""), "summary": m.get("summary", ""),
            # v6: the people of one card share a group
            "group": m.get("group", ""), "person": per.get("sam3_object", -1),
            "matte": os.path.isfile(os.path.join(d, "matte.npz")),
        })
    return out


def _card_frames_of(z, m):
    if "card_frame" in z.files:
        return [int(v) for v in z["card_frame"]]
    # v1 / v2: grey mode tracked card frames; plate mode image frames, which
    # are card frames minus the matte offset
    off = int(m.get("matte_offset", 0)) if m.get("background") == "plate" else 0
    return [int(v) + off for v in z["frame"]]


def track_meta(name):
    d = _track_dir(name)
    z = np.load(os.path.join(d, "track.npz"))
    m = _track_meta_file(d)
    v = z["vertices"]
    return {
        "name": _slug(name), "card": m.get("card", ""), "card_frames": _card_frames_of(z, m),
        "valid": [bool(x) for x in z["valid"]], "frames": int(v.shape[0]),
        "vertices": int(v.shape[1]), "faces": int(z["faces"].shape[0]),
        "fov_h": float(m.get("fov_h", 0) or 0), "size": m.get("size", [0, 0]),
        "version": m.get("version", ""), "summary": m.get("summary", ""),
        "space": "camera: x right, y down, z forward, metres",
    }


def track_verts_bytes(name):
    d = _track_dir(name)
    z = np.load(os.path.join(d, "track.npz"))
    v = z["vertices"].astype(np.float32) + z["cam_t"].astype(np.float32)[:, None, :]
    v[~z["valid"]] = 0
    return np.ascontiguousarray(v, dtype="<f4").tobytes()


def track_joints_bytes(name):
    d = _track_dir(name)
    z = np.load(os.path.join(d, "track.npz"))
    j = z["keypoints_3d"].astype(np.float32) + z["cam_t"].astype(np.float32)[:, None, :]
    j[~z["valid"]] = 0
    return np.ascontiguousarray(j, dtype="<f4").tobytes()


def track_faces_bytes(name):
    d = _track_dir(name)
    z = np.load(os.path.join(d, "track.npz"))
    return np.ascontiguousarray(z["faces"], dtype="<u4").tobytes()


# ---- v6: one person of a card, for the editor ---------------------------------
PERSON_VERSION = 1
# DWPose's body points the editor reads (nose, neck, shoulders, hips), from
# SAM 3D Body's MHR70 joints
_DW_FROM_MHR = {0: 0, 1: 69, 2: 6, 5: 5, 8: 10, 11: 9}


def person_contact(m, wide=0.15, band=0.02):
    """Where one person's feet touch on one frame, from their matte.
    m: bool [h, w]. Returns (contact, lowest), each [u, v] from the top left,
    or None. Contact is the lowest row at least `wide` of the person's usual
    width (so a rifle pointed down is not taken for the feet), its x the
    middle of the matte in a thin band just above that row. Lowest is the
    lowest pixel row at all (at the bottom edge: the feet are out of frame)."""
    h, w = m.shape
    rows = m.sum(axis=1)
    ys = np.nonzero(rows)[0]
    if ys.size == 0:
        return None, None
    yl = int(ys[-1])
    xl = np.nonzero(m[yl])[0]
    lowest = [float((xl.mean() + 0.5) / w), float((yl + 1.0) / h)]
    ref = float(np.percentile(rows[ys], 80))
    ok = np.nonzero(rows >= max(2.0, wide * ref))[0]
    if ok.size == 0:
        return None, lowest
    yc = int(ok[-1])
    b = max(1, int(round(band * h)))
    # the feet's x: the wide runs of the band only (a thin barrel beside
    # them does not pull it over)
    runs = []
    for row in m[max(0, yc - b + 1):yc + 1]:
        e = np.diff(np.concatenate([[0], row.astype(np.int8), [0]]))
        runs += list(zip(np.nonzero(e == 1)[0], np.nonzero(e == -1)[0]))
    big = max(r1 - r0 for r0, r1 in runs)
    keep = [(r0, r1) for r0, r1 in runs if r1 - r0 >= 0.25 * big]
    tot = sum(r1 - r0 for r0, r1 in keep)
    cx = sum((r0 + r1) / 2.0 * (r1 - r0) for r0, r1 in keep) / tot
    return [float(cx / w), float((yc + 1.0) / h)], lowest


def _person_pose(z, m, n_card):
    """The person's head, shoulders and hips per card frame, as DWPose's 18
    points [u, v, confidence] (only the six the editor reads are filled)."""
    pose = [None] * n_card
    if "keypoints_3d" not in z.files:
        return pose
    W, H = [float(v) for v in (m.get("size") or [0, 0])]
    if W <= 0 or H <= 0:
        return pose
    j = z["keypoints_3d"].astype(np.float64) + z["cam_t"].astype(np.float64)[:, None, :]
    f = z["focal"].astype(np.float64).reshape(-1)
    for i, cf in enumerate(_card_frames_of(z, m)):
        if not bool(z["valid"][i]) or not (1 <= cf <= n_card) or f[i] <= 0:
            continue
        pts = [[0.0, 0.0, 0.0] for _ in range(18)]
        for dw, mh in _DW_FROM_MHR.items():
            x, y, zz = j[i, mh]
            if zz <= 1e-3:
                continue
            u = (x * f[i] / zz + W / 2) / W
            v = (y * f[i] / zz + H / 2) / H
            if -0.5 < u < 1.5 and -0.5 < v < 1.5:
                pts[dw] = [round(float(u), 5), round(float(v), 5), 1.0]
        pose[cf - 1] = pts
    return pose


def person_info(name):
    """Everything the editor needs to stand one person up on their own card."""
    d = _track_dir(name)
    mf = os.path.join(d, "matte.npz")
    if not os.path.isfile(mf):
        raise FileNotFoundError("'%s' has no person matte (it was not tracked as one of "
                                "several people: run Body Track with SAM 3's track_data)" % name)
    m = _track_meta_file(d)
    key = "%d|%s|%s" % (PERSON_VERSION, os.path.getmtime(mf),
                         os.path.getmtime(os.path.join(d, "track.npz")))
    cache = os.path.join(d, "person.json")
    try:
        with open(cache, "r", encoding="utf-8") as fh:
            got = json.load(fh)
        if got.get("key") == key:
            return got
    except Exception:
        pass
    pm = np.load(mf)
    packed = pm["packed"]
    w, h = [int(v) for v in pm["size"]]
    n = int(packed.shape[0])
    contact, lowest, seen = [], [], 0
    for k in range(n):
        mk = np.unpackbits(packed[k], axis=-1, bitorder="little")[:, :w].astype(bool)
        c, lw = person_contact(mk)
        contact.append(c)
        lowest.append(lw)
        seen += lw is not None
    z = np.load(os.path.join(d, "track.npz"))
    per = m.get("person") or {}
    out = {
        "key": key, "name": _slug(name), "card": m.get("card", ""), "group": m.get("group", ""),
        "person": per.get("sam3_object", -1), "frames": n, "size": [w, h],
        "stride": int(packed.shape[2]), "seen": seen, "contact": contact, "lowest": lowest,
        "pose": _person_pose(z, m, n), "version": BODYTRACK_VERSION,
    }
    try:
        with open(cache, "w", encoding="utf-8") as fh:
            json.dump(out, fh)
    except Exception as e:  # a read-only folder: worked out again next time
        print("[On-Set Studio] could not keep %s: %s" % (cache, e), flush=True)
    return out


def person_matte_bytes(name):
    """The person's matte, frames x rows x bytes, bit 0 = the leftmost pixel."""
    d = _track_dir(name)
    mf = os.path.join(d, "matte.npz")
    if not os.path.isfile(mf):
        raise FileNotFoundError("'%s' has no person matte" % name)
    return np.ascontiguousarray(np.load(mf)["packed"], dtype=np.uint8).tobytes()


try:
    from aiohttp import web as _web
    from server import PromptServer as _PS

    _troutes = _PS.instance.routes

    def _err(e, status=400):
        return _web.json_response({"ok": False, "error": "%s" % e}, status=status)

    @_troutes.get("/on-set-studio/bodytrack/list")
    async def _bt_list(request):
        try:
            return _web.json_response({"ok": True, "tracks": track_list(), "dir": _TRACK_DIR})
        except Exception as e:
            return _err(e, 500)

    @_troutes.get("/on-set-studio/bodytrack/meta")
    async def _bt_meta(request):
        try:
            return _web.json_response(dict(ok=True, **track_meta(request.query.get("name", ""))))
        except FileNotFoundError as e:
            return _err(e, 404)
        except Exception as e:
            return _err(e, 500)

    @_troutes.get("/on-set-studio/bodytrack/verts")
    async def _bt_verts(request):
        try:
            return _web.Response(body=track_verts_bytes(request.query.get("name", "")),
                                 content_type="application/octet-stream")
        except FileNotFoundError as e:
            return _err(e, 404)
        except Exception as e:
            return _err(e, 500)

    @_troutes.get("/on-set-studio/bodytrack/joints")
    async def _bt_joints(request):
        try:
            return _web.Response(body=track_joints_bytes(request.query.get("name", "")),
                                 content_type="application/octet-stream")
        except FileNotFoundError as e:
            return _err(e, 404)
        except Exception as e:
            return _err(e, 500)

    @_troutes.get("/on-set-studio/bodytrack/faces")
    async def _bt_faces(request):
        try:
            return _web.Response(body=track_faces_bytes(request.query.get("name", "")),
                                 content_type="application/octet-stream")
        except FileNotFoundError as e:
            return _err(e, 404)
        except Exception as e:
            return _err(e, 500)

    @_troutes.get("/on-set-studio/bodytrack/person")
    async def _bt_person(request):
        try:
            return _web.json_response(dict(ok=True, **person_info(request.query.get("name", ""))))
        except FileNotFoundError as e:
            return _err(e, 404)
        except Exception as e:
            return _err(e, 500)

    @_troutes.get("/on-set-studio/bodytrack/matte")
    async def _bt_matte(request):
        try:
            return _web.Response(body=person_matte_bytes(request.query.get("name", "")),
                                 content_type="application/octet-stream")
        except FileNotFoundError as e:
            return _err(e, 404)
        except Exception as e:
            return _err(e, 500)

    ROUTES = "routes on"
except Exception as _e:  # outside ComfyUI (tests)
    ROUTES = "no routes (%s)" % _e

print("[On-Set Studio] %s: %s" % (BODYTRACK_VERSION, ROUTES), flush=True)
