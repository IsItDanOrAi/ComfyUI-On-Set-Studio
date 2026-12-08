r"""
onset_actorcard.py (actor-card-v6): bake the keyed actor into On-Set's plate
cache, so On-Set can stand him in the set as a card that casts his real
shadow.

v6 (2026-11-27): comments only.

v5 (2026-11-27): first shipped in On-Set Studio. Earlier versions were built
and tested outside it. OPTIONAL: nodes.py loads it on its own. A plain
message when ffmpeg or ffprobe is not on PATH. The plate cache format and
folder are unchanged, so cards baked by v4 still load.

v2 (2026-10-24: the card did not sit on the ground; a rifle barrel hung
below him). The card stood at the solve's floor spot, and the solve takes the
LOWEST pixel of the matte as his feet, which for a man holding a rifle
pointed down is the muzzle. Now each frame also gets his CONTACT point: the
lowest row of the matte that is still body-wide (a rifle barrel, a sling or
a stray strand is far narrower than a foot), smoothed over a few frames so
the card does not jitter, and written to the manifest. On-Set stands the
card where that point meets the ground. Frames where he runs off the bottom
of the frame have no contact of their own and borrow from their neighbours.

v3 (it held until he stood up). Borrowing a neighbour's PIXEL was
wrong: on a man who stood up with his feet out of frame, that pixel is his
knee, and On-Set stood the card on it. Frames with no contact are now left
empty (null) in the manifest, and On-Set borrows the neighbours' position on
the GROUND instead (editor-v370).

v4 (as he walked, he started to sink into the ground again; a skeleton
can set his height). While his feet are out of
frame and he walks, the ground positions either side are not enough: nothing
in the picture says how far away he is. His body does: a torso or a pair of
shoulders keeps its real size, so its size in the picture gives the
distance. Wire DWPose Estimator's POSE_KEYPOINT (comfyui_controlnet_aux, run
on the same footage) into pose_keypoints and each frame's skeleton is written
to the manifest ("pose", 18 OpenPose body points, x and y 0..1 from the top
left, plus confidence). On-Set measures his real torso and shoulder size on
the frames where his feet show and uses it to place him on the others.

Node: "On-Set Studio -- Actor Card Bake" (OnSetStudioActorCardBake)

Phase 2 of the light plan (2026-10-24): one sun in On-Set lights
everything. The set already casts and catches its shadows (editor-v367);
this puts HIM in the set. CorridorKey's cut-out (linear EXR, straight colour,
with alpha) is written as RGBA PNG frames into the same folder On-Set's plate
cache uses:

    <ComfyUI output>\on_set_studio\plate_cache\<name>\
        frame_00001.png ...     frame N+1 = footage frame N (1-based on disk,
                                the plate cache's own rule)
        manifest.json           the plate cache's own format (onset-plate-
                                cache-v1), so On-Set lists it like any plate

In On-Set: Footage tab, Actor page, Actor card, pick this name (v5; it
was under Environment > Sun & Sky when this was written). The card
stands at his solved floor spot on every frame, faces the solved camera and
fills its view, so his outline lands exactly where he is in the footage; the
sun then casts his silhouette onto the ground and the trees shadow him.

The frames are scaled down (max_width) because they only have to carry his
OUTLINE for the shadow and a preview in the viewport; the comp still uses
the full-size key.

Only what ComfyUI already has (numpy, PIL) plus ffmpeg on PATH (through the
CorridorKey reader).
"""

import json
import os
import re
import shutil
import time

import numpy as np

from . import onset_ck_colour as C

MODULE_VERSION = "actor-card-v6"


def _log(msg):
    print("[On-Set Studio] %s: %s" % (MODULE_VERSION, msg))


def _clean_path(p):
    p = (p or "").strip().strip('"').strip("'")
    return os.path.abspath(p) if p else ""


def plate_cache_dir():
    """The same folder On-Set Studio's nodes.py serves plates from."""
    try:
        import folder_paths
        base = folder_paths.get_output_directory()
    except Exception:
        base = os.path.abspath("output")
    d = os.path.join(base, "on_set_studio", "plate_cache")
    os.makedirs(d, exist_ok=True)
    return d


def onset_slug(name):
    """On-Set's own slug rule (nodes.py _slug), so the folder name and the
    name On-Set asks for are the same string."""
    s = re.sub(r"[^A-Za-z0-9 _-]", "", str(name or "")).strip()
    s = re.sub(r"\s+", "_", s)
    return s[:80] or "untitled"


def _load_done(folder):
    f = _clean_path(folder)
    path = os.path.join(f, "done.json")
    if not os.path.isfile(path):
        raise RuntimeError("no done.json in %s (wire result_folder from "
                           "CorridorKey: Key a Clip)" % (f or "(empty)"))
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def card_frame(rgba_lin, out_w):
    """[H, W, 4] linear straight RGBA -> PIL RGBA at out_w wide.
    Colour goes through the keyer's display curve (the picture CorridorKey's
    previews show); alpha is kept as is. The resize runs premultiplied
    (PIL's RGBa), so the colour hidden under zero alpha cannot bleed a dark
    fringe into the edge."""
    from PIL import Image
    h, w = rgba_lin.shape[:2]
    rgb = C.linear_to_display(rgba_lin[..., :3])
    a = np.clip(rgba_lin[..., 3:4], 0.0, 1.0)
    u8 = (np.clip(np.concatenate([rgb, a], axis=-1), 0, 1) * 255.0
          + 0.5).astype(np.uint8)
    pil = Image.fromarray(u8, "RGBA")
    if out_w and out_w < w:
        oh = max(1, int(round(h * out_w / float(w))))
        pil = pil.convert("RGBa").resize((out_w, oh), Image.LANCZOS).convert("RGBA")
    return pil


def contact_of(alpha, width_frac=0.12, cut=0.5):
    """One frame's alpha [H, W] -> (contact, lowest), each (u, v) in 0..1
    from the top left, or None.

    lowest: the lowest opaque pixel (what the solve calls his feet).
    contact: the lowest ROW that is at least width_frac of his typical width
    (the 90th percentile of his row widths), so a thin thing hanging below
    him (a barrel, a strap) is skipped; u is the middle of what is opaque in
    the bottom few rows of that body. None when he touches the frame's
    bottom edge there (his feet are out of frame)."""
    m = alpha >= cut
    h, w = m.shape
    widths = m.sum(axis=1)
    rows = np.nonzero(widths)[0]
    if rows.size == 0:
        return None, None
    lo = int(rows[-1])
    xs = np.nonzero(m[lo])[0]
    lowest = (float(xs.mean() + 0.5) / w, float(lo + 0.5) / h)
    ref = float(np.percentile(widths[rows], 90))
    need = max(2.0, ref * float(width_frac))
    body = np.nonzero(widths >= need)[0]
    if body.size == 0:
        return None, lowest
    r = int(body[-1])
    if r >= h - 2:
        return None, lowest  # out of frame at the bottom
    band = m[max(0, r - max(2, h // 100)):r + 1]
    xs = np.nonzero(band.any(axis=0))[0]
    return (float(xs.mean() + 0.5) / w, float(r + 1) / h), lowest


def smooth_contacts(pts, win=5, fill=False):
    """Median over win frames on u and v (skipping gaps). With fill, the
    gaps are filled by straight lines between their neighbours (v2); v3
    leaves them None for On-Set to fill on the ground. Returns the list and
    how many frames are gaps."""
    n = len(pts)
    have = [i for i, p in enumerate(pts) if p is not None]
    if not have:
        return [None] * n, n
    half = win // 2
    med = list(pts)
    for i in have:
        nb = [pts[j] for j in range(max(0, i - half), min(n, i + half + 1))
              if pts[j] is not None]
        med[i] = (float(np.median([p[0] for p in nb])),
                  float(np.median([p[1] for p in nb])))
    if not fill:
        return med, n - len(have)
    out = [None] * n
    filled = 0
    for i in range(n):
        if med[i] is not None:
            out[i] = med[i]
            continue
        prev = max([j for j in have if j < i], default=None)
        nxt = min([j for j in have if j > i], default=None)
        if prev is None:
            out[i] = med[nxt]
        elif nxt is None:
            out[i] = med[prev]
        else:
            t = (i - prev) / float(nxt - prev)
            out[i] = tuple(med[prev][k] + (med[nxt][k] - med[prev][k]) * t
                           for k in (0, 1))
        filled += 1
    return out, filled


def _people(frame_kp):
    """One frame of POSE_KEYPOINT -> (people, canvas w, canvas h)."""
    if isinstance(frame_kp, list):  # some packs nest one more level
        frame_kp = frame_kp[0] if frame_kp else {}
    if not isinstance(frame_kp, dict):
        return [], 0, 0
    return (frame_kp.get("people") or [], int(frame_kp.get("canvas_width") or 0),
            int(frame_kp.get("canvas_height") or 0))


def pick_skeleton(frame_kp, alpha, cut=0.5):
    """The OpenPose body (18 points) of the person who IS the keyed actor:
    the one with the most confident points landing inside his matte. Returns
    18 [x, y, conf] with x, y 0..1 from the top left, or None. Points are
    accepted in pixels of the canvas DWPose saw or already 0..1."""
    people, cw, ch = _people(frame_kp)
    if not people:
        return None
    h, w = alpha.shape
    best, best_score = None, 0.0
    for p in people:
        k = p.get("pose_keypoints_2d") or []
        if len(k) < 54:
            continue
        pts = np.asarray(k[:54], np.float32).reshape(18, 3)
        xy = pts[:, :2].copy()
        vis = pts[:, 2] > 0.05
        if not vis.any():
            continue
        if float(xy[vis].max()) > 1.5:  # pixels of the canvas
            xy[:, 0] /= float(max(1, cw))
            xy[:, 1] /= float(max(1, ch))
        score = 0.0
        for (x, y), c, v in zip(xy, pts[:, 2], vis):
            if not v:
                continue
            ix = int(min(w - 1, max(0, x * w)))
            iy = int(min(h - 1, max(0, y * h)))
            if alpha[iy, ix] >= cut:
                score += float(c)
        if score > best_score:
            best_score = score
            best = [[round(float(x), 5), round(float(y), 5),
                     round(float(c) if v else 0.0, 3)]
                    for (x, y), c, v in zip(xy, pts[:, 2], vis)]
    return best


class OnSetStudioActorCardBake:
    CATEGORY = "On-Set Studio/Footage"
    RETURN_TYPES = ("STRING", "INT", "STRING")
    RETURN_NAMES = ("card_name", "frame_count", "report")
    FUNCTION = "run"
    OUTPUT_NODE = True
    DESCRIPTION = ("Writes CorridorKey's keyed actor into On-Set Studio's plate "
                   "cache as RGBA frames, for the Actor card (Environment > "
                   "Sun & Sky) that casts his shadow in the set.")

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "ck_result_folder": ("STRING", {"default": "", "tooltip":
                "CorridorKey: Key a Clip's result_folder (needs the EXR "
                "output)."}),
            "name": ("STRING", {"default": "", "tooltip":
                "The name On-Set lists it under. Empty: the clip's name plus "
                "'_card'."}),
            "max_width": ("INT", {"default": 1024, "min": 256, "max": 4096,
                "step": 64, "tooltip": "Frames are scaled down to this width. "
                "The card only carries his outline for the shadow and a "
                "preview; 1024 is plenty."}),
            "overwrite": ("BOOLEAN", {"default": False, "tooltip":
                "Bake again even if a card with this name exists."}),
            "contact_width": ("FLOAT", {"default": 0.12, "min": 0.02,
                "max": 0.6, "step": 0.01, "tooltip": "v2: how wide (as a "
                "share of his usual width) the lowest part of him must be to "
                "count as his feet. Raise it if a held object still counts "
                "as the feet; lower it if a single side-on foot is missed."}),
        }, "optional": {
            "pose_keypoints": ("POSE_KEYPOINT", {"tooltip": "v4: DWPose "
                "Estimator's POSE_KEYPOINT for the SAME footage, every frame "
                "from frame 0. Lets On-Set keep him at the right distance "
                "while his feet are out of frame (his torso and shoulders "
                "keep their real size)."}),
        }}

    def run(self, ck_result_folder, name, max_width, overwrite,
            contact_width=0.12, pose_keypoints=None):
        t0 = time.time()
        # v5: the frames are decoded by ffmpeg; say so plainly if it is missing
        C.stop_if(C.missing_tools("ffmpeg", "ffprobe"), "Actor Card Bake")
        done = _load_done(ck_result_folder)
        if done.get("cutout_kind") != "exr":
            raise RuntimeError("this node needs CorridorKey's EXR output (the "
                               "keyer's output setting 'EXR, linear')")
        cut = done["cutout"]
        n = int(done.get("frames") or 0)
        fps = float(done.get("fps") or 24.0)
        clip = os.path.splitext(os.path.basename(done.get("clip") or "actor"))[0]
        slug = onset_slug(name.strip() or (clip + "_card"))
        out_dir = os.path.join(plate_cache_dir(), slug)
        manifest = os.path.join(out_dir, "manifest.json")
        if os.path.isfile(manifest) and not overwrite:
            with open(manifest, "r", encoding="utf-8") as fh:
                m = json.load(fh)
            text = ("Actor card %s: '%s' already baked (%d frames), tick "
                    "overwrite to redo" % (MODULE_VERSION, slug,
                                           int(m.get("frame_count", 0))))
            _log(text)
            return {"ui": {"text": [text]},
                    "result": (slug, int(m.get("frame_count", 0)), text)}
        if os.path.isdir(out_dir):
            shutil.rmtree(out_dir, ignore_errors=True)
        os.makedirs(out_dir, exist_ok=True)

        pbar = None
        try:
            import comfy.utils
            pbar = comfy.utils.ProgressBar(max(1, n))
        except Exception:
            pass
        count = 0
        size = None
        contacts = []
        lowests = []
        poses = []
        kp_list = list(pose_keypoints) if pose_keypoints is not None else None
        for fr in C.read_rgb_frames(cut, start=0, count=0, rgba=True):
            try:
                import comfy.model_management as mm
                if mm.processing_interrupted():
                    raise mm.InterruptProcessingException()
            except ImportError:
                pass
            pil = card_frame(fr, int(max_width))
            ct, lw = contact_of(fr[..., 3], float(contact_width))
            contacts.append(ct)
            lowests.append(lw)
            if kp_list is not None:
                i = len(poses)
                poses.append(pick_skeleton(kp_list[i], fr[..., 3])
                             if i < len(kp_list) else None)
            count += 1
            pil.save(os.path.join(out_dir, "frame_%05d.png" % count),
                     compress_level=3)
            size = pil.size
            if pbar is not None:
                pbar.update(1)
        if count == 0:
            raise RuntimeError("no frames read from %s" % cut)
        w, h = size
        own = sum(1 for p in contacts if p is not None)
        smooth, filled = smooth_contacts(contacts)
        rnd = lambda p: None if p is None else [round(p[0], 5), round(p[1], 5)]
        with open(manifest, "w", encoding="utf-8") as fh:
            json.dump({
                "version": "onset-plate-cache-v1",
                "name": slug,
                "slug": slug,
                "source": "%s (CorridorKey cut-out, %s)" % (cut, MODULE_VERSION),
                "frame_count": count,
                "fps": round(fps, 6),
                "width": w,
                "height": h,
                "aspect": round(w / float(max(1, h)), 6),
                "every_nth_frame": 1,
                "fit": "aspect kept",
                "anchor": "center",
                "kind": "actor_card",
                # v2: per frame (frame_00001 first), u, v from the top left
                "contact": [rnd(p) for p in smooth],
                "lowest": [rnd(p) for p in lowests],
                # v4: per frame, 18 OpenPose body points [x, y, conf] or null
                "pose": poses if kp_list is not None else None,
                "contact_rule": "lowest row at least %.2f of his width, "
                                "median of 5 frames, null = feet out of "
                                "frame" % float(contact_width),
                "created": time.strftime("%Y-%m-%d %H:%M:%S"),
            }, fh, indent=2)
        text = ("Actor card %s: '%s', %d frames at %dx%d (RGBA), %.3f fps, "
                "%.0f s\n-> %s\nIn On-Set: Environment > Sun & Sky > Actor "
                "card, pick '%s'."
                % (MODULE_VERSION, slug, count, w, h, fps, time.time() - t0,
                   out_dir, slug))
        text += ("\nContact (his feet): measured on %d of %d frames; %d "
                 "out of frame at the bottom (On-Set takes those from the "
                 "frames either side, on the ground)" % (own, count, filled))
        if kp_list is not None:
            got = sum(1 for p in poses if p)
            text += ("\nSkeleton: %d of %d frames (DWPose gave %d frames)"
                     % (got, count, len(kp_list)))
            if len(kp_list) != count:
                text += ("\nNOTE: DWPose's frame count differs from the "
                         "key's; they must both start at footage frame 0")
        else:
            text += ("\nSkeleton: none wired (pose_keypoints); frames with "
                     "his feet out of frame use the ground positions either "
                     "side")
        if own == 0:
            text += ("\nWARNING: no contact found; On-Set falls back to the "
                     "solve's floor spot")
        if n and count != n:
            text += ("\nNOTE: CorridorKey reported %d frames, %d were read"
                     % (n, count))
        _log(text.replace("\n", " | "))
        return {"ui": {"text": [text]}, "result": (slug, count, text)}


NODE_CLASS_MAPPINGS = {"OnSetStudioActorCardBake": OnSetStudioActorCardBake}
NODE_DISPLAY_NAME_MAPPINGS = {"OnSetStudioActorCardBake": "On-Set Studio -- Actor Card Bake"}
