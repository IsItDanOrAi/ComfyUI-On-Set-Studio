r"""
onset_corridorkey.py (corridorkey-v5): CorridorKey 2.0 green screen keying
inside ComfyUI, for On-Set Studio's footage workflow.

v5 (2026-11-27): comments only.

v4 (2026-11-27): first shipped in On-Set Studio. Earlier versions were built
and tested outside it. OPTIONAL: nodes.py loads it on its own, and it needs
nothing until a node runs. Node keys OnSetStudioCorridorKey and
OnSetStudioCorridorKeyLoad, routes /on-set-studio/corridorkey/..., front end
web/onset_corridorkey.js. Before keying, ONE message lists everything missing
(the CorridorKey folder, its venv and weights, ffmpeg, ffprobe) and points to
the README. Results go to <output>\corridorkey\ with the same cache key as
v3, so those keys are found and reused.

v3 (2026-11-05): whether to key again should be decided by `rerun`, not
by whether there is a box, and the node is often used as a loader. A new
last setting, `reuse`:
  * "newest key of this clip" (the default): the node is a loader. It hands
    out the newest finished key of this clip, whatever box or settings it
    was made with, so a copy of the node elsewhere in a workflow gets the
    SAME key. Test keys (test_frames) are only used when there is nothing
    else. The report says what that key was made with (its box, its
    settings) and flags every setting on this node that differs ("!!"), so
    a change never silently does nothing: tick rerun to key with them.
  * "only if the settings match": v2's behaviour (each set of settings is
    its own key), for trying settings.
  * rerun (ticked) keys again, as before, in either mode.
  The picture on the node also shows the box of the key in use (dashed).
  New keys record the clip's size and date in done.json, so "newest key of
  this clip" never picks a key of an older file with the same name; keys
  made before v3 are matched by path alone.

v2 (2026-11-04: crew and gear kept out of the key with a dragged box,
crop and paste back):
  * The node shows a frame of the clip (web/onset_corridorkey.js). Drag a box on
    it: only what is inside is keyed. One box for the whole shot. "Whole
    frame" clears it. The box is saved in the hidden keep_box widget as
    fractions of the frame (x, y, w, h).
  * With a box, the converted frames are CROPPED to it, SAM3's hint is made
    on the crop (or a wired hint_mask is cropped), and CorridorKey keys the
    crop. Its alpha and cutout are then PASTED BACK into full-size frames at
    the same spot, with nothing (alpha 0, black) outside the box, under the
    same folder names. So every reader (On-Set's Actor card, the camera
    solve, Load Result) gets plate-size frames exactly as before. done.json records the box
    in pixels ("keep_box") and the size keyed ("keyed_size").
  * The box needs the S-Log3 route (the clip is converted to EXR frames
    here, so the crop is free). A Rec.709 clip with a box stops and says so.
  * No box = exactly v1: the same command, the same files, and the same
    saved-result folder name (the box joins the settings only when set), so
    keys made with v1 are still reused.
  * RULING, mirrored box maths: rhu, crop_pixels and even_box mirror
    web/onset_corridorkey.js (crop_pixels with even sizes), so the info row under the picture shows the exact pixels
    that will be keyed. Change both files together. The box's corner is
    also kept on even pixels, so a video output pads back without a shift.
  * Routes for the picture: /on-set-studio/corridorkey/ping, /probe and /frame
    (a frame of the clip as a PNG, converted like CorridorKey's own
    first_frame.png when the clip is S-Log3).

TWO NODES
  CorridorKey: Key a Clip (OnSetStudioCorridorKey)
      Keys one clip ONCE and saves the result to disk. Running it again with
      the same clip and settings reuses the saved result in a moment (tick
      `rerun` to key again). It is an output node, so it can be queued on
      its own.
  CorridorKey: Load Result (OnSetStudioCorridorKeyLoad)
      Reads a saved result back as IMAGE + MASK at a chosen size, for H3 or
      anything else downstream.

HOW A KEY RUNS (all from the node, no .bat needed)
  1. ComfyUI's own models are unloaded so the GPU is free.
  2. Log footage is converted to scene-linear Rec.709 half-float EXR frames
     (onset_ck_colour.py: the clip's own 12-bit codes, Sony's S-Log3 curve and
     S-Gamut3.Cine primaries). Rec.709 footage is sent as it is.
  3. The hint: SAM3 (through ComfyUI-RMBG) marks the subject on the FIRST frame only, one phrase at a time
     ("person, gun"), joined. SAM3 is unloaded before step 4. A wired
     hint_mask replaces SAM3.
  4. CorridorKey runs in its OWN folder and venv (C:\dev\CorridorKey2.0 by
     default; see the README) as a separate process on
     the chosen GPU, offline. ComfyUI's venv and CorridorKey's never share
     packages, and every bit of CorridorKey's VRAM is freed when it exits.
  5. The converted frames are deleted (unless keep_converted), done.json is
     written, and a preview of the first, middle and last frames comes out.

WHERE RESULTS GO
  <ComfyUI output>\corridorkey\<clip name>_<8 characters>\
      done.json            what was keyed, with which settings, and where
      first_frame.png      frame 1 as converted, to check the colour
      hint.png             the hint CorridorKey was given (white = subject)
      ck\...               CorridorKey's own outputs: alpha and cutout
      ck_log.txt           everything CorridorKey printed
  The 8 characters come from the clip (path, size, date) and the settings,
  so a different setting gets its own folder and nothing is overwritten.
  `rerun` moves the old folder to <name>_old_<date-time> first.

Only what ComfyUI already has (numpy, torch, PIL) plus ffmpeg and ffprobe on
PATH. No pip installs in ComfyUI.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import time

import numpy as np

from . import onset_ck_colour as C
from . import onset_ck_sam3 as S3

MODULE_VERSION = "corridorkey-v5"
CACHE_KEY = "ck-cache-1"        # changes only when old results must not be reused

DEFAULT_FOLDER = r"C:\dev\CorridorKey2.0"

INPUT_COLOURS = {
    "S-Log3 / S-Gamut3.Cine": ("slog3", "sgamut3cine"),
    "S-Log3 / S-Gamut3": ("slog3", "sgamut3"),
    "Rec.709 (normal video, sent as is)": ("rec709", None),
}
OUTPUTS = {
    "EXR, linear (for compositing)": "exr",
    "video, Rec.709 (smaller)": "video",
}
HINTS = {
    "SAM3, first frame": "sam3",
    "none (CorridorKey picks the subject)": "none",
}
BACKGROUNDS = ["straight (colour as keyed, use with the MASK)", "black",
               "mid grey", "white", "checker"]


def _log(msg):
    print("[On-Set Studio] %s: %s" % (MODULE_VERSION, msg))


def _clean_path(p):
    """Windows 'Copy as path' wraps the path in quotes."""
    p = os.path.expandvars((p or "").strip().strip('"').strip("'"))
    return os.path.abspath(p) if p else ""


def _output_root():
    try:
        import folder_paths
        base = folder_paths.get_output_directory()
    except Exception:
        base = os.path.join(os.getcwd(), "output")
    return os.path.join(base, "corridorkey")


def _ck_problems(folder):
    """v4: (folder, venv python, what is missing), without stopping."""
    folder = _clean_path(folder)
    py = os.path.join(folder, "venv", "Scripts", "python.exe")
    if os.name != "nt":
        alt = os.path.join(folder, "venv", "bin", "python")
        if os.path.isfile(alt):
            py = alt
    problems = []
    if not os.path.isfile(os.path.join(folder, "infer.py")):
        problems.append("infer.py is not in %s" % folder)
    if not os.path.isfile(py):
        problems.append("no venv in %s (set CorridorKey 2.0 up as the "
                        "README says)" % folder)
    for rel in (os.path.join("weights", "corridorkey_v2.safetensors"),
                os.path.join("weights", "foundation_stats.safetensors")):
        if not os.path.isfile(os.path.join(folder, rel)):
            problems.append("%s is missing in %s (run "
                            "scripts/download_weights.py there)" % (rel, folder))
    return folder, py, ["CorridorKey 2.0: " + p for p in problems]



def _job_key(clip, st, settings, mask_sig):
    h = hashlib.sha256()
    h.update(json.dumps({"k": CACHE_KEY, "clip": os.path.abspath(clip).lower(),
                         "size": st.st_size, "mtime": int(st.st_mtime),
                         "settings": settings, "mask": mask_sig},
                        sort_keys=True).encode("utf-8"))
    return h.hexdigest()


def _phrases(text):
    return [p.strip() for p in re.split(r"[,;\n]", text or "") if p.strip()]


# ---------------------------------------------------- v2: the keep box
def rhu(v):
    """Round half up. MIRRORED (rhu in web/onset_corridorkey.js)."""
    import math
    return int(math.floor(v + 0.5))


def _clampi(v, lo, hi):
    return max(lo, min(hi, v))


def crop_pixels(crop, width, height, even=False):
    """Pixel box (x0, y0, x1, y1) for a normalized crop. MIRRORED (cropPixels
    in web/onset_corridorkey.js)."""
    if crop is None:
        x0, y0, x1, y1 = 0, 0, width, height
    else:
        x0 = _clampi(rhu(crop["x"] * width), 0, width - 1)
        y0 = _clampi(rhu(crop["y"] * height), 0, height - 1)
        x1 = _clampi(rhu((crop["x"] + crop["w"]) * width), x0 + 1, width)
        y1 = _clampi(rhu((crop["y"] + crop["h"]) * height), y0 + 1, height)
    if even:
        cw, ch = x1 - x0, y1 - y0
        if cw % 2:
            cw = cw - 1 if cw > 1 else (2 if width >= 2 else 1)
        if ch % 2:
            ch = ch - 1 if ch > 1 else (2 if height >= 2 else 1)
        x0 = min(x0, width - cw)
        y0 = min(y0, height - ch)
        x1, y1 = x0 + cw, y0 + ch
    return x0, y0, x1, y1


def even_box(crop, width, height):
    """The keep box in pixels: even sizes, and the corner on even pixels too.
    MIRRORED (evenBox in web/onset_corridorkey.js)."""
    x0, y0, x1, y1 = crop_pixels(crop, width, height, even=True)
    cw, ch = x1 - x0, y1 - y0
    x0 -= x0 % 2
    y0 -= y0 % 2
    return x0, y0, x0 + cw, y0 + ch


def parse_box(text):
    """The keep_box widget ("" or JSON {x, y, w, h} as fractions) -> a crop
    dict, or None for the whole frame."""
    t = (text or "").strip()
    if not t:
        return None
    try:
        d = json.loads(t)
        c = {k: float(d[k]) for k in ("x", "y", "w", "h")}
    except Exception:
        raise RuntimeError("keep_box is not readable (%r). Press Whole frame on the "
                           "node and drag the box again" % t[:80])
    if c["w"] <= 0 or c["h"] <= 0:
        return None
    if c["x"] <= 0.001 and c["y"] <= 0.001 and c["w"] >= 0.998 and c["h"] >= 0.998:
        return None
    return c


def _exr_names(folder):
    files = sorted(f for f in os.listdir(folder) if f.lower().endswith(".exr"))
    if not files:
        raise RuntimeError("no EXR frames in %s" % folder)
    m = re.match(r"^(.*?)(\d+)(\.\w+)$", files[0])
    if not m:
        raise RuntimeError("cannot read the numbering of %s" % files[0])
    return files, m.group(1), m.group(2), m.group(3)


def paste_exr_folder(src, dst, W, H, x0, y0, fps, keyed=None):
    """v2: every EXR frame of src (keyed at the box's size) into a full W x H
    frame at x0, y0, nothing outside (0 in every channel, so alpha 0),
    written to dst under the same names. The channel layout is kept (RGB,
    RGBA or one grey channel); frames are written as half float, ZIP16."""
    files, prefix, digits, ext = _exr_names(src)
    pr = C.probe(os.path.join(src, files[0]))
    pf = (pr.get("pix_fmt") or "").lower()
    w, h = int(pr["width"]), int(pr["height"])
    if keyed and (w, h) != tuple(keyed):
        raise RuntimeError("CorridorKey wrote %dx%d frames in %s, not the box's %dx%d, "
                           "so they cannot be pasted back" % (w, h, src, keyed[0], keyed[1]))
    if pf.startswith(("gray", "ya")):
        fmt, ch = "grayf32le", 1
    elif pf.startswith(("gbra", "rgba", "bgra", "argb", "abgr")):
        fmt, ch = "gbrapf32le", 4
    else:
        fmt, ch = "gbrpf32le", 3
    first = int(digits)
    pattern_in = os.path.join(src, "%s%%0%dd%s" % (prefix, len(digits), ext))
    os.makedirs(dst, exist_ok=True)
    pattern_out = os.path.join(dst, "%s%%0%dd%s" % (prefix, len(digits), ext))
    rd = subprocess.Popen([C._exe("ffmpeg"), "-v", "error", "-start_number", str(first),
                           "-i", pattern_in, "-map", "0:v:0", "-pix_fmt", fmt,
                           "-f", "rawvideo", "-"], stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, creationflags=C._no_window())
    wr = subprocess.Popen([C._exe("ffmpeg"), "-v", "error", "-y", "-f", "rawvideo",
                           "-pix_fmt", fmt, "-s", "%dx%d" % (W, H),
                           "-r", "%.6f" % (fps or 24.0), "-i", "-", "-c:v", "exr",
                           "-format", "half", "-compression", "zip16",
                           "-start_number", str(first), pattern_out],
                          stdin=subprocess.PIPE, stderr=subprocess.PIPE,
                          creationflags=C._no_window())
    size = w * h * ch * 4
    full = np.zeros((ch, H, W), dtype="<f4")
    n = 0
    try:
        while True:
            buf = C._read_exact(rd.stdout, size)
            if buf is None:
                break
            full[:] = 0.0
            full[:, y0:y0 + h, x0:x0 + w] = np.frombuffer(buf, dtype="<f4").reshape(ch, h, w)
            wr.stdin.write(full.tobytes())
            n += 1
    finally:
        C._close(rd)
        try:
            wr.stdin.close()
        except Exception:
            pass
        err = wr.stderr.read().decode("utf-8", "replace") if wr.stderr else ""
        code = wr.wait()
    if code != 0:
        raise RuntimeError("pasting %s back to full size failed: %s" % (src, err.strip()[:300]))
    if n != len(files):
        raise RuntimeError("pasting %s back: %d frames read of %d" % (src, n, len(files)))
    return n, fmt


def paste_video(src, dst, W, H, x0, y0):
    """v2: a keyed video (box size) padded back to W x H, black outside."""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    codec = (["-c:v", "prores_ks", "-profile:v", "3"] if dst.lower().endswith(".mov")
             else ["-c:v", "libx264", "-crf", "12", "-preset", "veryfast", "-pix_fmt", "yuv420p"])
    p = subprocess.run([C._exe("ffmpeg"), "-v", "error", "-y", "-i", src, "-map", "0:v:0",
                        "-vf", "pad=%d:%d:%d:%d:black" % (W, H, x0, y0)] + codec + [dst],
                       capture_output=True, creationflags=C._no_window())
    if p.returncode != 0:
        raise RuntimeError("pasting %s back to full size failed: %s"
                           % (src, p.stderr.decode("utf-8", "replace")[-300:]))


def paste_back(box_dir, ck_dir, W, H, x0, y0, fps, keyed=None):
    """v2: every output CorridorKey wrote under box_dir, full size, at the
    same place under ck_dir. Other files are copied as they are."""
    notes = []
    for dp, dirs, files in os.walk(box_dir):
        rel = os.path.relpath(dp, box_dir)
        out = os.path.normpath(os.path.join(ck_dir, rel))
        exrs = [f for f in files if f.lower().endswith(".exr")]
        if exrs:
            n, fmt = paste_exr_folder(dp, out, W, H, x0, y0, fps, keyed)
            notes.append("%s: %d frames (%s)" % (rel, n, fmt.replace("f32le", "")))
        for f in files:
            if f.lower().endswith(".exr"):
                continue
            os.makedirs(out, exist_ok=True)
            if f.lower().endswith((".mov", ".mp4", ".mkv")):
                paste_video(os.path.join(dp, f), os.path.join(out, f), W, H, x0, y0)
                notes.append("%s: video" % os.path.join(rel, f))
            else:
                shutil.copy2(os.path.join(dp, f), os.path.join(out, f))
    return notes


# ------------------------------------------------- v3: reuse the newest key
REUSE = ["newest key of this clip", "only if the settings match"]


def _same_clip(done, clip, st):
    if os.path.normcase(os.path.abspath(done.get("clip") or "")) != os.path.normcase(clip):
        return False
    if "clip_size" in done and int(done["clip_size"]) != st.st_size:
        return False
    if "clip_mtime" in done and int(done["clip_mtime"]) != int(st.st_mtime):
        return False
    return True


def newest_key(clip, st):
    """v3: (folder, done.json) of the newest finished key of this clip, full
    keys before test keys; None when there is none. Folders moved aside by a
    rerun (_old_) are skipped."""
    root = _output_root()
    if not os.path.isdir(root):
        return None
    stem = re.sub(r"[^\w\-]+", "_", os.path.splitext(os.path.basename(clip))[0])[:60]
    best = None
    for name in os.listdir(root):
        if not name.startswith(stem + "_") or "_old_" in name:
            continue
        dp = os.path.join(root, name, "done.json")
        if not os.path.isfile(dp):
            continue
        try:
            with open(dp, "r", encoding="utf-8") as f:
                done = json.load(f)
        except Exception:
            continue
        if not _same_clip(done, clip, st):
            continue
        full = not (done.get("settings") or {}).get("test_frames")
        rank = (1 if full else 0, str(done.get("created", "")))
        if best is None or rank > best[0]:
            best = (rank, os.path.join(root, name), done)
    return (best[1], best[2]) if best else None


def describe_key(done, settings, mask_sig):
    """v3: report lines, what the key in use was made with, and "!!" for
    each setting on the node that differs."""
    lines = []
    kb = done.get("keep_box")
    if kb:
        lines.append("  made with the keep box %dx%d at %d,%d"
                     % (kb[2] - kb[0], kb[3] - kb[1], kb[0], kb[1]))
    else:
        lines.append("  made with the whole frame (no keep box)")
    ds = done.get("settings") or {}
    diff = []
    names = {"input_colour": "input_colour", "output": "output", "hint": "hint",
             "hint_prompt": "hint_prompt", "hint_quality": "hint_quality",
             "despill_strength": "despill_strength", "test_frames": "test_frames"}
    for k, label in names.items():
        if k in ds and k in settings and ds[k] != settings[k]:
            diff.append("%s is %r here, %r in the key" % (label, settings[k], ds[k]))
    mine = settings.get("keep_box")
    theirs = ds.get("keep_box")
    if mine is None and theirs is not None:
        lines.append("  this node has no box of its own: it is used as a loader")
    elif (mine is None) != (theirs is None) or (mine and theirs and any(
            abs(mine[k] - theirs[k]) > 1e-4 for k in ("x", "y", "w", "h"))):
        diff.append("the box on this node is not the key's box")
    if mask_sig and mask_sig != done.get("hint_mask"):
        diff.append("the wired hint_mask was not used for this key")
    for d in diff:
        lines.append("  !! not what this key was made with: " + d)
    return lines


def _save_png(path, arr01, mode="RGB"):
    from PIL import Image
    a = np.clip(np.asarray(arr01) * 255.0 + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(a, mode).save(path)


def _interrupted():
    try:
        import comfy.model_management as mm
        return bool(mm.processing_interrupted())
    except Exception:
        return False


def _raise_interrupt():
    try:
        import comfy.model_management as mm
        raise mm.InterruptProcessingException()
    except ImportError:
        raise RuntimeError("interrupted")


def _free_comfy_vram():
    try:
        import comfy.model_management as mm
        mm.unload_all_models()
        mm.soft_empty_cache()
        return True
    except Exception:
        return False


def _progress(total):
    try:
        import comfy.utils
        return comfy.utils.ProgressBar(max(1, int(total)))
    except Exception:
        return None


def _child_env(folder, gpu):
    env = dict(os.environ)
    venv = env.pop("VIRTUAL_ENV", None)
    for k in ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP"):
        env.pop(k, None)
    if venv:
        drop = os.path.normcase(os.path.join(venv, "Scripts"))
        env["PATH"] = os.pathsep.join(
            p for p in env.get("PATH", "").split(os.pathsep)
            if os.path.normcase(p.rstrip("\\/")) != drop)
    env.update({
        "HF_HOME": os.path.join(folder, "hf_home"),
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "HF_HUB_DISABLE_TELEMETRY": "1",
        "PYTHONNOUSERSITE": "1",
        "PYTHONUNBUFFERED": "1",
        "OPENCV_IO_ENABLE_OPENEXR": "1",
        "CUDA_VISIBLE_DEVICES": str(int(gpu)),
    })
    return env


_TQDM = re.compile(r"(\d+)/(\d+)\s*\[")


def _run_ck(cmd, cwd, env, log_path):
    """Runs CorridorKey, forwarding what it prints to the console (progress
    lines at most every 2 s) and into ck_log.txt. Stops it on Cancel.
    Returns (exit code, full text)."""
    flags = C._no_window()
    p = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, creationflags=flags)
    lines = []
    state = {"last_print": 0.0}
    pbar = _progress(100)

    def pump():
        buf = b""
        while True:
            ch = p.stdout.read(1)
            if not ch:
                break
            if ch in (b"\n", b"\r"):
                line = buf.decode("utf-8", "replace").strip()
                buf = b""
                if not line:
                    continue
                m = _TQDM.search(line)
                if m and pbar is not None:
                    try:
                        pbar.update_absolute(int(m.group(1)), int(m.group(2)))
                    except Exception:
                        pass
                now = time.time()
                if ch == b"\n" or not m:
                    lines.append(line)
                    print("[CorridorKey] " + line)
                elif now - state["last_print"] > 2.0:
                    state["last_print"] = now
                    print("[CorridorKey] " + line)
                    if lines and _TQDM.search(lines[-1]):
                        lines[-1] = line
                    else:
                        lines.append(line)
            else:
                buf += ch
        if buf.strip():
            lines.append(buf.decode("utf-8", "replace").strip())

    t = threading.Thread(target=pump, daemon=True)
    t.start()
    try:
        while p.poll() is None:
            if _interrupted():
                p.kill()
                p.wait()
                t.join(timeout=5)
                _write_text(log_path, "\n".join(lines) + "\nSTOPPED by Cancel\n")
                _raise_interrupt()
            time.sleep(0.25)
    finally:
        t.join(timeout=10)
    text = "\n".join(lines)
    _write_text(log_path, text + "\n")
    return p.returncode, text


def _write_text(path, text):
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
    except Exception:
        pass


def _find_output(ck_dir, name):
    """CorridorKey's output for `name` (alpha, cutout): an EXR folder or a
    video file somewhere under ck_dir. Returns (path, 'exr'|'video') or
    (None, None)."""
    best = (None, None)
    for dp, dirs, files in os.walk(ck_dir):
        for d in sorted(dirs):
            if name in d.lower():
                full = os.path.join(dp, d)
                if any(f.lower().endswith(".exr") for f in os.listdir(full)):
                    return full, "exr"
        for f in sorted(files):
            fl = f.lower()
            if name in fl and fl.endswith((".mov", ".mp4", ".mkv")):
                best = (os.path.join(dp, f), "video")
    return best


def _checker(h, w, cell=16):
    yy, xx = np.mgrid[0:h, 0:w]
    c = ((yy // cell + xx // cell) % 2).astype(np.float32)
    g = 0.35 + 0.3 * c
    return np.stack([g, g, g], axis=-1)


def _to_display(rgb, linear):
    return C.linear_to_display(rgb) if linear else np.clip(rgb, 0.0, 1.0)


def _resize(t_hwc, long_edge):
    """torch [H, W, C] -> resized so the long edge is long_edge (area)."""
    import torch
    import torch.nn.functional as F
    h, w = int(t_hwc.shape[0]), int(t_hwc.shape[1])
    if not long_edge or max(h, w) <= long_edge:
        return t_hwc
    s = long_edge / float(max(h, w))
    nh, nw = max(1, int(round(h * s))), max(1, int(round(w * s)))
    x = t_hwc.permute(2, 0, 1).unsqueeze(0)
    x = F.interpolate(x, size=(nh, nw), mode="area")
    return x[0].permute(1, 2, 0)


def _composite(rgb, a, background):
    if background.startswith("straight"):
        return rgb
    h, w = rgb.shape[:2]
    if background == "black":
        bg = np.zeros_like(rgb)
    elif background == "mid grey":
        bg = np.full_like(rgb, 0.46)
    elif background == "white":
        bg = np.ones_like(rgb)
    else:
        bg = _checker(h, w)
    a3 = a[..., None]
    return rgb * a3 + bg * (1.0 - a3)


def _read_frame(done, index):
    """(display rgb [H, W, 3], alpha [H, W]) for one saved frame."""
    gen = C.read_rgb_frames(done["cutout"], start=index, count=1, rgba=True)
    try:
        f = next(gen, None)
    finally:
        gen.close()
    if f is None:
        return None, None
    rgb = _to_display(f[..., :3], done.get("cutout_kind") == "exr" and done.get("linear"))
    return rgb, np.clip(f[..., 3], 0.0, 1.0)


def _count_frames(path, kind):
    if kind == "exr":
        return sum(1 for f in os.listdir(path) if f.lower().endswith(".exr"))
    try:
        return int(C.probe(path, count=True)["frames"])
    except Exception:
        return 0


def _preview(done, long_edge=640):
    import torch
    n = int(done.get("frames") or 1)
    picks = sorted(set([0, n // 2, max(0, n - 1)]))
    out = []
    for i in picks:
        rgb, a = _read_frame(done, i)
        if rgb is None:
            continue
        comp = _composite(rgb, a, "checker")
        out.append(_resize(torch.from_numpy(np.ascontiguousarray(comp)), long_edge))
    if not out:
        return torch.zeros((1, 64, 64, 3))
    h = min(int(t.shape[0]) for t in out)
    w = min(int(t.shape[1]) for t in out)
    return torch.stack([t[:h, :w] for t in out]).float()


# ============================================================ key a clip
class OnSetStudioCorridorKey:
    CATEGORY = "On-Set Studio/Footage"
    RETURN_TYPES = ("STRING", "IMAGE", "STRING")
    RETURN_NAMES = ("result_folder", "preview", "report")
    FUNCTION = "key"
    OUTPUT_NODE = True
    DESCRIPTION = ("Keys a green or blue screen clip once with CorridorKey 2.0 "
                   "and saves the result. Same clip and settings again = "
                   "the saved result, in a moment.")

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "clip_path": ("STRING", {"default": "", "tooltip":
                    "Full path to the clip. Shift + right-click the file in "
                    "Explorer, Copy as path, paste here (the quotes are fine)."}),
                "input_colour": (list(INPUT_COLOURS), {"tooltip":
                    "What the camera recorded. S-Log3 is converted to linear "
                    "light first, which CorridorKey's edges need."}),
                "output": (list(OUTPUTS), {"tooltip":
                    "EXR: scene-linear frames, full quality, for compositing "
                    "(more disk). Video: Rec.709 files, smaller."}),
                "hint": (list(HINTS), {"tooltip":
                    "A hint is a black and white picture of the first frame: "
                    "white = keep. SAM3 makes it from the words below. "
                    "CorridorKey carries it through the rest of the clip."}),
                "hint_prompt": ("STRING", {"default": "person, gun", "tooltip":
                    "What to keep, comma separated. Each is found on its own "
                    "and joined, so a held prop counts."}),
                "hint_quality": ("FLOAT", {"default": 0.75, "min": 0.0, "max": 1.0,
                    "step": 0.05, "tooltip": "How much CorridorKey trusts the "
                    "hint. 0.95 artist matte, 0.75 good automatic hint, 0.5 rough."}),
                "despill_strength": ("FLOAT", {"default": 0.5, "min": 0.0,
                    "max": 1.0, "step": 0.05, "tooltip":
                    "Green spill removed from the cutout: 0 none, 1 full."}),
                "test_frames": ("INT", {"default": 0, "min": 0, "max": 100000,
                    "tooltip": "0 = the whole clip. A number keys only the "
                    "first that many frames, for a quick test."}),
                "gpu": ("INT", {"default": 0, "min": 0, "max": 7, "tooltip":
                    "CUDA index of the card CorridorKey runs on. 0 is the "
                    "first card."}),
                "corridorkey_folder": ("STRING", {"default": DEFAULT_FOLDER, "tooltip":
                    "v4. The folder CorridorKey 2.0 was set up in: it holds "
                    "infer.py, venv and weights. See the README, 'Optional: "
                    "footage tools'."}),
                "keep_converted": ("BOOLEAN", {"default": False, "tooltip":
                    "Keep the temporary linear EXR frames made from log "
                    "footage (several GB). Off = deleted after the key."}),
                "rerun": ("BOOLEAN", {"default": False, "tooltip":
                    "Key again even if a saved result exists. The old "
                    "result is moved aside, not deleted."}),
                # v2: written by the box on the node (web/onset_corridorkey.js);
                # last, so saved workflows keep their widget order
                "keep_box": ("STRING", {"default": "", "tooltip":
                    "v2. Set by dragging a box on the picture: only inside "
                    "it is keyed. Empty = the whole frame."}),
                # v3: last, so saved workflows keep their widget order
                "reuse": (REUSE, {"default": REUSE[0], "tooltip":
                    "v3. newest key of this clip: the node hands out the "
                    "newest key of the clip, whatever it was made with (a "
                    "loader); the report flags settings that differ. only if "
                    "the settings match: each set of settings is its own key. "
                    "rerun keys again in either mode."}),
            },
            "optional": {
                "hint_mask": ("MASK", {"tooltip": "Your own first-frame hint "
                    "(white = keep). Replaces SAM3 when wired."}),
            },
        }

    @classmethod
    def IS_CHANGED(cls, clip_path="", rerun=False, **kw):
        if rerun:
            return float("nan")
        clip = _clean_path(clip_path)
        try:
            st = os.stat(clip)
        except OSError:
            return "missing"
        if kw.get("reuse", REUSE[0]) == REUSE[0]:
            got = newest_key(clip, st)
            if got:
                return "%s|%s" % (got[0], got[1].get("created", ""))
        settings = {k: v for k, v in kw.items()
                    if k not in ("hint_mask", "corridorkey_folder", "gpu", "keep_box", "reuse")}
        try:
            box = parse_box(kw.get("keep_box", ""))
        except RuntimeError:
            return float("nan")
        if box is not None:
            settings["keep_box"] = {k: round(v, 6) for k, v in box.items()}
        return _job_key(clip, st, settings, "")

    # ------------------------------------------------------------------
    def key(self, clip_path, input_colour, output, hint, hint_prompt,
            hint_quality, despill_strength, test_frames, gpu,
            corridorkey_folder, keep_converted, rerun, keep_box="",
            reuse=None, hint_mask=None):
        t0 = time.time()
        report = ["CorridorKey keyer %s" % MODULE_VERSION]
        clip = _clean_path(clip_path)
        if not os.path.isfile(clip):
            raise RuntimeError("clip not found: %s" % (clip or "(empty)"))
        # v4: everything missing in one message
        folder, py, problems = _ck_problems(corridorkey_folder)
        C.stop_if(problems + C.missing_tools("ffmpeg", "ffprobe"),
                  "CorridorKey: Key a Clip")
        kind, gamut = INPUT_COLOURS[input_colour]
        out_kind = OUTPUTS[output]
        hint_kind = HINTS[hint]

        mask_sig = ""
        if hint_mask is not None:
            m = hint_mask[0] if hint_mask.dim() == 3 else hint_mask
            mask_sig = hashlib.sha256(
                (m.float().cpu().numpy() > 0.5).tobytes()).hexdigest()[:16]
        settings = {"input_colour": input_colour, "output": output,
                    "hint": hint, "hint_prompt": hint_prompt,
                    "hint_quality": hint_quality,
                    "despill_strength": despill_strength,
                    "test_frames": test_frames, "keep_converted": keep_converted}
        # v2: the box joins the settings only when set, so a key without one
        # finds v1's saved result (same folder name)
        box = parse_box(keep_box)
        if box is not None:
            settings["keep_box"] = {k: round(v, 6) for k, v in box.items()}
            if kind != "slog3":
                raise RuntimeError("the keep box needs an S-Log3 clip in this version "
                                   "(a Rec.709 clip is sent to CorridorKey as it is, so "
                                   "it cannot be cropped). Press Whole frame on the node")
        st = os.stat(clip)
        # v3: the loader. The newest key of this clip, whatever it was made with
        if not rerun and (reuse or REUSE[0]) == REUSE[0]:
            got = newest_key(clip, st)
            if got:
                job, done = got
                report.append("newest key of this clip reused (keyed %s, %d frames): %s"
                              % (done.get("created", "?"), done.get("frames", 0), job))
                report += describe_key(done, settings, mask_sig)
                report.append("tick rerun to key it again with this node's settings")
                text = "\n".join(report)
                _log(text.replace("\n", " | "))
                return (job, _preview(done), text)
            report.append("no finished key of this clip yet: keying it")
        key = _job_key(clip, st, settings, mask_sig)
        stem = re.sub(r"[^\w\-]+", "_", os.path.splitext(os.path.basename(clip))[0])[:60]
        job = os.path.join(_output_root(), "%s_%s" % (stem, key[:8]))
        done_path = os.path.join(job, "done.json")

        if os.path.isfile(done_path) and not rerun:
            with open(done_path, "r", encoding="utf-8") as f:
                done = json.load(f)
            report.append("saved result reused (keyed %s, %d frames): %s"
                          % (done.get("created", "?"), done.get("frames", 0), job))
            report.append("tick rerun to key it again")
            text = "\n".join(report)
            _log(text.replace("\n", " | "))
            return (job, _preview(done), text)

        if os.path.isdir(job):
            old = "%s_old_%s" % (job, time.strftime("%Y%m%d_%H%M%S"))
            os.rename(job, old)
            report.append("previous result moved to %s" % old)
        os.makedirs(job, exist_ok=True)
        ck_dir = os.path.join(job, "ck")

        pr = C.probe(clip, count=True)
        W, H = pr["width"], pr["height"]
        total = pr["frames"]
        n = min(int(test_frames), total) if test_frames and total else (int(test_frames) or total)
        report.append("clip %s: %dx%d, %s fps, %d frames, %s %s, matrix %s"
                      % (os.path.basename(clip), W, H, pr["fps_text"], total,
                         pr["codec"], pr["pix_fmt"], pr["matrix"]))
        if test_frames:
            report.append("TEST: first %d frames only" % n)
        bx0, by0, bx1, by1 = even_box(box, W, H) if box is not None else (0, 0, W, H)
        BW, BH = bx1 - bx0, by1 - by0
        if box is not None:
            report.append("keep box: %d,%d to %d,%d (%dx%d, %.0f%% of the frame); "
                          "only this is keyed, then pasted back at full size"
                          % (bx0, by0, bx1, by1, BW, BH, 100.0 * BW * BH / float(W * H)))

        freed = _free_comfy_vram()
        report.append("ComfyUI models unloaded first" if freed else
                      "could not ask ComfyUI to unload its models")

        # ---------------------------------------------------- 1. convert
        lin_dir = None
        t1 = time.time()
        if kind == "slog3":
            lin_dir = os.path.join(job, "_linear_in")
            conv = C.LogConverter(gamut, pr["matrix"])
            reader = C.YuvReader(clip, W, H, n)
            writer = C.ExrWriter(lin_dir, BW, BH, pr["fps"])
            pbar = _progress(n)
            first = None
            count = 0
            try:
                while True:
                    f = reader.read()
                    if f is None:
                        break
                    lin = conv(*f)
                    if first is None:
                        first = C.linear_to_display(lin)
                    writer.write(lin[by0:by1, bx0:bx1] if box is not None else lin)
                    count += 1
                    if pbar is not None:
                        pbar.update_absolute(count, n)
                    if _interrupted():
                        break
            finally:
                reader.close()
                writer.close()
            if _interrupted():
                _raise_interrupt()
            if count == 0:
                raise RuntimeError("no frames could be read from the clip")
            n = count
            report.append("converted %d frames: S-Log3 / %s to scene-linear "
                          "Rec.709 half EXR in %.0f s"
                          % (count, "S-Gamut3.Cine" if gamut == "sgamut3cine"
                             else "S-Gamut3", time.time() - t1))
            ck_input, linear = lin_dir, True
        else:
            gen = C.read_rgb_frames(clip, count=1)
            first = next(gen, None)
            gen.close()
            if first is None:
                raise RuntimeError("no frames could be read from the clip")
            first = np.clip(first, 0.0, 1.0)
            ck_input, linear = clip, False
            report.append("Rec.709 clip sent to CorridorKey as it is")
        _save_png(os.path.join(job, "first_frame.png"), first)
        first_k = np.ascontiguousarray(first[by0:by1, bx0:bx1]) if box is not None else first

        # ---------------------------------------------------- 2. hint
        hint_png = None
        if hint_mask is not None:
            import torch
            import torch.nn.functional as F
            m = hint_mask[0] if hint_mask.dim() == 3 else hint_mask
            m = F.interpolate(m.float()[None, None], size=(H, W), mode="bilinear")[0, 0]
            hm = (m.cpu().numpy() > 0.5)[by0:by1, bx0:bx1]
            hint_png = os.path.join(job, "hint.png")
            _save_png(hint_png, hm.astype(np.float32), "L")
            report.append("hint: your hint_mask (%.1f%% of the frame)" % (100.0 * hm.mean()))
        elif hint_kind == "sam3":
            import torch
            phrases = _phrases(hint_prompt)
            if not phrases:
                raise RuntimeError("hint is SAM3 but hint_prompt is empty")
            s = S3.Sam3Hint()
            try:
                hm, notes = s.mask(torch.from_numpy(np.ascontiguousarray(first_k))[None], phrases)
            finally:
                s.close()
            if hm.mean() < 0.0005:
                raise RuntimeError("SAM3 found nothing for '%s' on the first "
                                   "frame%s. Try other words, wire a hint_mask, "
                                   "or set hint to none." % (hint_prompt,
                                   " inside the keep box" if box is not None else ""))
            hint_png = os.path.join(job, "hint.png")
            _save_png(hint_png, hm.astype(np.float32), "L")
            report.append("hint: SAM3 (%s) on frame 1, unloaded after: %s; "
                          "together %.1f%%" % (s.model or "RMBG's built-in model",
                                               "; ".join(notes), 100.0 * hm.mean()))
        else:
            report.append("hint: none, CorridorKey picks the subject")

        # ---------------------------------------------------- 3. CorridorKey
        def build(fps_arg):
            cmd = [py, os.path.join(folder, "infer.py"),
                   "--input", ck_input, "--output_dir", ck_dir,
                   "--outputs", "alpha", "cutout",
                   "--despill_strength", "%.3f" % despill_strength]
            if linear:
                cmd += ["--frame_dir_linear", "--frame_dir_fps", fps_arg]
            if out_kind == "exr":
                cmd += ["--output_format", "exr"]
            if hint_png:
                cmd += ["--hint_first_frame", hint_png,
                        "--hint_quality", "%.3f" % hint_quality]
            if not linear and test_frames:
                cmd += ["--num_frames", str(n), "--start_mode", "begin"]
            return cmd

        # v2: with a box CorridorKey writes the crop to ck_box\, pasted back
        # into ck\ at full size afterwards
        if box is not None:
            ck_dir = os.path.join(job, "ck_box")
        env = _child_env(folder, gpu)
        log_path = os.path.join(job, "ck_log.txt")
        t2 = time.time()
        fps_arg = "%.6g" % (pr["fps"] or 24.0)
        cmd = build(fps_arg)
        _log("running CorridorKey on GPU %d: %s" % (gpu, " ".join(cmd)))
        code, text = _run_ck(cmd, folder, env, log_path)
        if code != 0 and "frame_dir_fps" in text and "invalid int" in text:
            fps_arg = str(int(round(pr["fps"] or 24.0)))
            report.append("CorridorKey wants a whole-number fps; ran with %s" % fps_arg)
            code, text = _run_ck(build(fps_arg), folder, env, log_path)
        if code != 0:
            tail = "\n".join(text.splitlines()[-15:])
            raise RuntimeError("CorridorKey stopped (exit %s). Last lines:\n%s\n"
                               "Full log: %s" % (code, tail, log_path))
        report.append("CorridorKey finished in %.0f s (GPU %d)" % (time.time() - t2, gpu))
        if box is not None:
            t3 = time.time()
            box_dir, ck_dir = ck_dir, os.path.join(job, "ck")
            notes = paste_back(box_dir, ck_dir, W, H, bx0, by0, pr["fps"], (BW, BH))
            shutil.rmtree(box_dir, ignore_errors=True)
            report.append("pasted back to %dx%d at %d,%d in %.0f s: %s"
                          % (W, H, bx0, by0, time.time() - t3, "; ".join(notes) or "nothing found"))

        cut, cut_kind = _find_output(ck_dir, "cutout")
        alpha, alpha_kind = _find_output(ck_dir, "alpha")
        if not cut:
            raise RuntimeError("CorridorKey ran but no cutout was found in %s" % ck_dir)
        written = _count_frames(cut, cut_kind)
        if written and written != n:
            report.append("NOTE: %d frames went in, %d came out" % (n, written))
        n = written or n

        # ---------------------------------------------------- 4. tidy, save
        if lin_dir and not keep_converted:
            shutil.rmtree(lin_dir, ignore_errors=True)
            report.append("temporary linear frames deleted")
        done = {
            "module": MODULE_VERSION, "cache_key": CACHE_KEY,
            "created": time.strftime("%Y-%m-%d %H:%M:%S"),
            "clip": clip, "settings": settings, "frames": n,
            "fps": pr["fps"], "fps_text": pr["fps_text"],
            "width": W, "height": H,
            "linear": bool(linear and cut_kind == "exr"),
            "cutout": cut, "cutout_kind": cut_kind,
            "alpha": alpha, "alpha_kind": alpha_kind,
            "hint": hint_png, "first_frame": os.path.join(job, "first_frame.png"),
            "converted_frames": lin_dir if (lin_dir and keep_converted) else None,
            "keep_box": [bx0, by0, bx1, by1] if box is not None else None,
            "clip_size": st.st_size, "clip_mtime": int(st.st_mtime),
            "hint_mask": mask_sig or None,
            "keyed_size": [BW, BH],
            "seconds": round(time.time() - t0, 1),
        }
        with open(done_path, "w", encoding="utf-8") as f:
            json.dump(done, f, indent=2)
        report.append("saved: %s (%.0f s in all)" % (job, time.time() - t0))
        text = "\n".join(report)
        _write_text(os.path.join(job, "report.txt"), text + "\n")
        _log(text.replace("\n", " | "))
        return (job, _preview(done), text)


# ============================================================ load a result
class OnSetStudioCorridorKeyLoad:
    CATEGORY = "On-Set Studio/Footage"
    RETURN_TYPES = ("IMAGE", "MASK", "FLOAT", "INT", "STRING")
    RETURN_NAMES = ("images", "mask", "fps", "frame_count", "report")
    FUNCTION = "load"
    DESCRIPTION = "Reads a saved CorridorKey result back as IMAGE + MASK."

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "result_folder": ("STRING", {"default": "", "tooltip":
                    "Wire result_folder from the keyer, or paste a folder "
                    "from output\\corridorkey."}),
                "start_frame": ("INT", {"default": 0, "min": 0, "max": 100000}),
                "frame_count": ("INT", {"default": 0, "min": 0, "max": 100000,
                    "tooltip": "0 = to the end."}),
                "every_nth": ("INT", {"default": 1, "min": 1, "max": 100}),
                "max_long_edge": ("INT", {"default": 1344, "min": 0, "max": 8192,
                    "tooltip": "Frames are shrunk so the long side is at most "
                    "this (0 = full size). 1344 matches H3's canvas and keeps "
                    "memory sane: a full clip at full size is many GB."}),
                "background": (BACKGROUNDS,),
            },
        }

    def load(self, result_folder, start_frame, frame_count, every_nth,
             max_long_edge, background):
        import torch
        # v4: the frames are decoded by ffmpeg; say so plainly if it is missing
        C.stop_if(C.missing_tools("ffmpeg", "ffprobe"), "CorridorKey: Load Result")
        folder = _clean_path(result_folder)
        path = os.path.join(folder, "done.json")
        if not os.path.isfile(path):
            raise RuntimeError("no done.json in %s (key the clip first)" % folder)
        with open(path, "r", encoding="utf-8") as f:
            done = json.load(f)
        total = int(done.get("frames") or 0)
        start = min(int(start_frame), max(0, total - 1))
        avail = len(range(start, total, every_nth)) if total else 0
        count = min(int(frame_count), avail) if frame_count else avail
        linear = bool(done.get("linear"))
        imgs, masks = [], []
        pbar = _progress(count)
        # read every frame from start, keep every nth (ffmpeg selects them)
        for i, f in enumerate(C.read_rgb_frames(done["cutout"], start=start,
                                                count=count, step=every_nth,
                                                rgba=True)):
            rgb = _to_display(f[..., :3], linear)
            a = np.clip(f[..., 3], 0.0, 1.0)
            comp = _composite(rgb, a, background)
            t = _resize(torch.from_numpy(np.ascontiguousarray(
                np.concatenate([comp, a[..., None]], axis=-1))), max_long_edge)
            imgs.append(t[..., :3].float())
            masks.append(t[..., 3].float())
            if pbar is not None:
                pbar.update_absolute(i + 1, count)
        if not imgs:
            raise RuntimeError("no frames read from %s" % done["cutout"])
        images = torch.stack(imgs)
        mask = torch.stack(masks)
        fps = float(done.get("fps") or 24.0) / max(1, every_nth)
        report = ("%d frames from %d (every %d), %dx%d, %s, from %s"
                  % (len(imgs), start, every_nth, images.shape[2], images.shape[1],
                     background.split(" (")[0], done["cutout"]))
        return (images, mask, fps, len(imgs), report)


NODE_CLASS_MAPPINGS = {
    "OnSetStudioCorridorKey": OnSetStudioCorridorKey,
    "OnSetStudioCorridorKeyLoad": OnSetStudioCorridorKeyLoad,
}
NODE_DISPLAY_NAME_MAPPINGS = {
    "OnSetStudioCorridorKey": "On-Set Studio -- CorridorKey: Key a Clip",
    "OnSetStudioCorridorKeyLoad": "On-Set Studio -- CorridorKey: Load Result",
}


# ============================================================ v2: routes
# For the box on the node (web/onset_corridorkey.js): ping (version check), probe
# (the clip's size and frame count) and frame (one frame as a PNG, at most
# 1280 px across, converted like first_frame.png when the clip is S-Log3).
ROUTE_BASE = "/on-set-studio/corridorkey"
_FRAME_CACHE = {}


def preview_frame(clip, index, colour, long_edge=1280):
    """PNG bytes of frame `index` of the clip, for the picture on the node."""
    import io
    from PIL import Image
    clip = _clean_path(clip)
    if not os.path.isfile(clip):
        raise ValueError("clip not found: %s" % (clip or "(empty)"))
    st = os.stat(clip)
    key = (clip.lower(), st.st_size, int(st.st_mtime), int(index), colour, long_edge)
    if key in _FRAME_CACHE:
        return _FRAME_CACHE[key]
    pr = C.probe(clip)
    W, H = pr["width"], pr["height"]
    kind, gamut = INPUT_COLOURS.get(colour, ("rec709", None))
    sel = ["-vf", "select=eq(n\\,%d)" % max(0, int(index)), "-fps_mode", "passthrough"]
    if kind == "slog3":
        fmt, ch = "yuv444p16le", 3
    else:
        fmt, ch = "rgb48le", 3
    p = subprocess.run([C._exe("ffmpeg"), "-v", "error", "-i", clip, "-map", "0:v:0"] + sel +
                       ["-frames:v", "1", "-pix_fmt", fmt, "-f", "rawvideo", "-"],
                       capture_output=True, creationflags=C._no_window())
    need = W * H * ch * 2
    if p.returncode != 0 or len(p.stdout) < need:
        raise ValueError("frame %d could not be read from the clip%s" % (
            index, (": " + p.stderr.decode("utf-8", "replace")[-200:]) if p.stderr else ""))
    if kind == "slog3":
        a = np.frombuffer(p.stdout[:need], dtype="<u2").reshape(3, H, W)
        rgb = C.linear_to_display(C.LogConverter(gamut, pr["matrix"])(a[0], a[1], a[2]))
    else:
        rgb = np.frombuffer(p.stdout[:need], dtype="<u2").reshape(H, W, 3).astype(np.float32) / 65535.0
    im = Image.fromarray((np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")
    if max(W, H) > long_edge:
        s = long_edge / float(max(W, H))
        im = im.resize((max(1, int(round(W * s))), max(1, int(round(H * s)))), Image.BILINEAR)
    buf = io.BytesIO()
    im.save(buf, "PNG")
    data = buf.getvalue()
    if len(_FRAME_CACHE) > 24:
        _FRAME_CACHE.clear()
    _FRAME_CACHE[key] = data
    return data


def _register_routes():
    try:
        import asyncio
        from aiohttp import web
        from server import PromptServer
    except Exception as ex:
        _log("HTTP routes NOT registered (%s); the box on the node will not show a picture" % ex)
        return
    routes = PromptServer.instance.routes

    @routes.get(ROUTE_BASE + "/ping")
    async def dans_ck_ping(request):
        return web.json_response({"ok": True, "module_version": MODULE_VERSION})

    @routes.get(ROUTE_BASE + "/probe")
    async def dans_ck_probe(request):
        clip = _clean_path(request.rel_url.query.get("path", ""))
        if not os.path.isfile(clip):
            return web.json_response({"ok": False, "error": "Clip not found: %s" % (clip or "(empty)")})
        try:
            loop = asyncio.get_running_loop()
            pr = await loop.run_in_executor(None, C.probe, clip)
        except Exception as ex:
            return web.json_response({"ok": False, "error": "Could not read the clip: %s" % ex})
        return web.json_response({"ok": True, "width": pr["width"], "height": pr["height"],
                                  "frames": pr["frames"], "fps": pr["fps"],
                                  "name": os.path.basename(clip)})

    @routes.get(ROUTE_BASE + "/newest")
    async def dans_ck_newest(request):
        clip = _clean_path(request.rel_url.query.get("path", ""))
        try:
            st = os.stat(clip)
        except OSError:
            return web.json_response({"ok": False, "error": "Clip not found"})
        got = newest_key(clip, st)
        if not got:
            return web.json_response({"ok": True, "found": False})
        job, done = got
        return web.json_response({"ok": True, "found": True, "folder": job,
                                  "created": done.get("created", ""),
                                  "keep_box": done.get("keep_box"),
                                  "width": done.get("width"), "height": done.get("height"),
                                  "test": bool((done.get("settings") or {}).get("test_frames"))})

    @routes.get(ROUTE_BASE + "/frame")
    async def dans_ck_frame(request):
        q = request.rel_url.query
        try:
            idx = int(q.get("n", "0"))
        except ValueError:
            idx = 0
        try:
            loop = asyncio.get_running_loop()
            data = await loop.run_in_executor(None, preview_frame, q.get("path", ""), idx,
                                              q.get("colour", ""))
        except ValueError as ex:
            return web.Response(status=404, text=str(ex))
        except Exception as ex:
            return web.Response(status=500, text="Could not make the picture: %s" % ex)
        return web.Response(body=data, content_type="image/png",
                            headers={"Cache-Control": "no-store"})


_register_routes()
