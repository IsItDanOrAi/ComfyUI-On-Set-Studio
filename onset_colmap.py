r"""
onset_colmap.py (colmap-solve-v9): solve the real camera of a green screen
clip from its tracking markers and set, for On-Set Studio's Footage tab.

v9 (2026-11-27): comments, and the missing-venv message names pycolmap
4.2.1, the version the solve was tested with. No other change.

v8 (2026-11-27): first shipped in On-Set Studio. Earlier versions were
built and tested outside it. OPTIONAL: nodes.py loads it on its own, and it
needs nothing until the node runs. ONE message lists everything missing (the
COLMAP venv, ffmpeg, ffprobe) and points to the README. Solves go to
<output>\colmap\ with the same cache key as v7, so those solves are reused.

v7 (2026-11-01): the actor marker jumped from him to her whenever he
was cut off by the frame edge (v5 took the biggest piece clear of the edge
on every frame). It now stays on the person it started on, and skips the
frames where they are not clear of the edge.

v6 (two v5 runs, 2026-10-31): the worker's lens search is rebuilt
(colmap-solve-v3, see its header): v5 tried lenses on a sample of the frames,
which COLMAP could not place at all, and then let the lens drift from the
shortest, which on a test shot settled 32% off with every frame placed.
Each lens tried now places every frame; the report lists them. Saved solves
of v5 are not reused (the cache key changed).

v5 (2026-10-31, a test shot): refined from the 50 mm given, the solve
placed 2 of 164 frames with a 95 mm lens; held, it placed all 164 but needed
a large lens distortion. And many shots come without camera details, so the
lens has to be allowed to be unknown.
  - THE LENS (the worker, colmap-solve-v3): with refine_lens on, every
    frame is placed with the lens given HELD. If that places under 90% of
    the frames or needs a large lens distortion, or lens_mm is 0 (UNKNOWN),
    a ladder of common lenses is tried, each placing every frame held, and
    the one with the most frames, the least lens distortion and the lowest
    error wins. Then the lens is fine-tuned. One full solve per lens tried,
    so an unknown lens takes several times longer. The report lists it all.
  - THE ACTOR is measured on the biggest piece of the matte that does not
    touch the frame edge. The matte also holds whatever else was keyed (on
    that test shot a lamp and a stand at the edge), which made v4 skip
    147 of 164 frames and measure the lamp as part of him.
  - A POOR solve says why, in the report.

v4 (2026-10-22, an outdoor test shot): refine_lens is ON by default. A
solve with the lens held at the 50 mm given was
wrong; refined, COLMAP found 34 mm and the solve then matched the plate to
1 px. And the report now WARNS: COLMAP always fits the lens distortion (k1),
and with the focal length held at a wrong value it soaks the error up as a
large k1, so a big k1 on a held lens is the tell that lens_mm is wrong. A
refined lens far from the one given gets a note too, and so does a large k1
either way, because On-Set renders an undistorted lens.

ONE NODE
  COLMAP: Solve Camera (OnSetStudioColmapSolve)
      Takes a CorridorKey result (wire result_folder from the keyer), so it
      knows the clip and has the actor's matte. Solves ONCE and saves the
      result; the same input and settings again reuse it (tick `rerun`).

HOW A SOLVE RUNS (all from the node)
  1. Frames of the ORIGINAL clip (markers, floor, walls, clutter) are
     written as JPGs at the solve size; log footage is shown as normal
     Rec.709 for this (onset_ck_colour.py).
  2. Each frame's mask comes from the CorridorKey alpha: the actor, grown by
     `matte_grow` pixels, is black, so COLMAP ignores him. Only the static
     set carries the solve.
  3. COLMAP runs in its OWN folder and venv (C:\dev\COLMAP by default; see
     the README) as a separate process, through pycolmap:
     one camera for the whole clip, with the lens you give (`lens_mm` on
     `sensor_width_mm`) as the starting value, refined from the footage
     (v4 default; early tests on a sparse set drifted when refined, a real
     shot was only right refined) or held fixed with refine_lens off;
     neighbouring frames matched; incremental mapping.
  4. The result is turned into STAGE space: Y up (the floor's normal, found
     from the solved points), the floor at Y = 0, the first camera looking
     down -Z (three.js convention, what On-Set uses).
  5. v3: THE ACTOR IS MEASURED on every frame from his matte and the solved
     floor: where his lowest point meets the floor, and how high the top of
     him stands above that spot. The stage origin is his floor spot on the
     first frame he is measured, so On-Set's character stands where he
     stood. Scale is still not set here (COLMAP has no sense of size):
     solve.json carries the actor's measured height, and On-Set scales the
     whole solve so his tallest frame matches the model's height times
     "tallest pose" (2026-10-20: the X/Y Bot is the ruler).

WHERE RESULTS GO
  <ComfyUI output>\colmap\<clip name>_<8 characters>\
      solve.json      everything On-Set needs, in stage space (see below)
      preview_frame1.png, preview_plan.png   the node's two preview panels
      report.txt      the node's report
      colmap_log.txt  everything COLMAP printed
      images\ masks\  the frames and masks it solved from
      work\           COLMAP's own files (database, models, text export)

Only what ComfyUI already has (numpy, torch, PIL) plus ffmpeg and ffprobe.
"""

import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import threading
import time

import numpy as np

from . import onset_ck_colour as C

MODULE_VERSION = "colmap-solve-v9"
CACHE_KEY = "colmap-cache-3"  # v6: the lens search changed (v5: rounds)
DEFAULT_FOLDER = r"C:\dev\COLMAP"
WORKER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "onset_colmap_worker.py")


def _log(msg):
    print("[On-Set Studio] %s: %s" % (MODULE_VERSION, msg))


def _clean_path(p):
    p = os.path.expandvars((p or "").strip().strip('"').strip("'"))
    return os.path.abspath(p) if p else ""


def _output_root():
    try:
        import folder_paths
        base = folder_paths.get_output_directory()
    except Exception:
        base = os.path.join(os.getcwd(), "output")
    return os.path.join(base, "colmap")


def _colmap_problems(folder):
    """v8: (folder, venv python, what is missing), without stopping."""
    folder = _clean_path(folder)
    py = os.path.join(folder, "venv", "Scripts", "python.exe")
    if os.name != "nt" and not os.path.isfile(py):
        py = os.path.join(folder, "venv", "bin", "python")
    if not os.path.isfile(py):
        return folder, py, ["COLMAP: no venv in %s (set it up as the README "
                            "says: a venv there with pycolmap 4.2.1 and numpy)" % folder]
    return folder, py, []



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


def _progress(total):
    try:
        import comfy.utils
        return comfy.utils.ProgressBar(max(1, int(total)))
    except Exception:
        return None


def _child_env(threads):
    env = dict(os.environ)
    venv = env.pop("VIRTUAL_ENV", None)
    for k in ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP"):
        env.pop(k, None)
    if venv:
        drop = os.path.normcase(os.path.join(venv, "Scripts"))
        env["PATH"] = os.pathsep.join(
            p for p in env.get("PATH", "").split(os.pathsep)
            if os.path.normcase(p.rstrip("\\/")) != drop)
    env.update({"PYTHONNOUSERSITE": "1", "PYTHONUNBUFFERED": "1"})
    if threads:
        env["OMP_NUM_THREADS"] = str(int(threads))
    return env


_REG = re.compile(r"num_reg_frames=(\d+)")


def _run_worker(cmd, env, log_path, total=0):
    """Runs the worker; COLMAP's own chatter goes to colmap_log.txt, the
    console shows the worker's [colmap] lines, anything that looks like an
    error, and (v2) how many frames the solve has placed, every 25, so a
    long CPU solve never looks stalled. Stops it on Cancel. Returns (exit
    code, worker lines)."""
    pbar = _progress(total) if total else None
    state = {"shown": 0}
    p = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, creationflags=C._no_window())
    mine = []
    logf = open(log_path, "w", encoding="utf-8")

    def pump():
        for raw in iter(p.stdout.readline, b""):
            line = raw.decode("utf-8", "replace").rstrip()
            if not line:
                continue
            logf.write(line + "\n")
            m = _REG.search(line)
            if m:
                k = int(m.group(1))
                if pbar is not None:
                    try:
                        pbar.update_absolute(min(k, total), total)
                    except Exception:
                        pass
                if k >= state["shown"] + 25:
                    state["shown"] = k - k % 25
                    print("[colmap] placed %d of %d frames so far" % (k, total))
            low = line.lower()
            if line.startswith("[colmap]") or "error" in low or "traceback" in low:
                mine.append(line)
                print(line if line.startswith("[colmap]") else "[colmap] " + line)

    t = threading.Thread(target=pump, daemon=True)
    t.start()
    try:
        while p.poll() is None:
            if _interrupted():
                p.kill()
                p.wait()
                t.join(timeout=5)
                logf.write("STOPPED by Cancel\n")
                logf.close()
                _raise_interrupt()
            time.sleep(0.25)
    finally:
        t.join(timeout=10)
        if not logf.closed:
            logf.close()
    return p.returncode, mine


def _resize_rgb(arr01, w, h):
    from PIL import Image
    a = np.clip(arr01 * 255.0 + 0.5, 0, 255).astype(np.uint8)
    im = Image.fromarray(a, "RGB")
    return im if im.size == (w, h) else im.resize((w, h), Image.LANCZOS)


def _scaled_frames(source, w, h, count, pix_fmt, chans, dtype):
    """v2: frames shrunk to w x h by ffmpeg (area average) BEFORE they reach
    Python, from a video file or a numbered EXR/PNG folder. Yields arrays
    [chans, h, w] in ffmpeg's plane order. Log codes and float alpha come
    through the scaler unchanged in kind (tested: S-Log3 codes 420, 600 and
    700 came back exact). v1 decoded and converted every frame at full
    size, which made preparing 378 frames take about 7 minutes."""
    if os.path.isdir(source):
        files = sorted(f for f in os.listdir(source) if f.lower().endswith((".exr", ".png")))
        if not files:
            raise RuntimeError("no EXR or PNG frames in %s" % source)
        m = re.match(r"^(.*?)(\d+)(\.\w+)$", files[0])
        pattern = os.path.join(source, "%s%%0%dd%s" % (m.group(1), len(m.group(2)), m.group(3)))
        inputs = ["-start_number", str(int(m.group(2))), "-i", pattern]
    else:
        inputs = ["-i", source]
    cmd = [C._exe("ffmpeg"), "-v", "error"] + inputs + ["-map", "0:v:0"]
    if count:
        cmd += ["-frames:v", str(int(count))]
    cmd += ["-vf", "scale=%d:%d:flags=area" % (w, h), "-pix_fmt", pix_fmt,
            "-f", "rawvideo", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         creationflags=C._no_window())
    size = w * h * chans * np.dtype(dtype).itemsize
    try:
        while True:
            buf = C._read_exact(p.stdout, size)
            if buf is None:
                break
            yield np.frombuffer(buf, dtype=dtype).reshape(chans, h, w)
    finally:
        C._close(p)


def _save_previews(sdir, pv, only_missing=False):
    """v2: the two preview panels also go into the solve folder."""
    from PIL import Image
    for i, name in enumerate(("preview_frame1.png", "preview_plan.png")):
        path = os.path.join(sdir, name)
        if i >= int(pv.shape[0]) or (only_missing and os.path.isfile(path)):
            continue
        try:
            Image.fromarray((pv[i].numpy() * 255).clip(0, 255).astype(np.uint8)).save(path)
        except Exception:
            pass


def _dilate(m, g):
    """Grow a bool mask by g pixels (a (2g+1) square), as two separable
    running maxima. v2: replaces PIL's MaxFilter, which took about 0.8 s a
    frame at 1024 px and was most of v1's 7-minute frame preparation."""
    g = int(g)
    if g <= 0:
        return m
    out = m.copy()
    for s in range(1, g + 1):
        out[s:, :] |= m[:-s, :]
        out[:-s, :] |= m[s:, :]
    m2 = out.copy()
    for s in range(1, g + 1):
        out[:, s:] |= m2[:, :-s]
        out[:, :-s] |= m2[:, s:]
    return out


def _mask_from_alpha(alpha, w, h, grow):
    """255 = use for the solve, 0 = the actor (grown)."""
    from PIL import Image
    a = Image.fromarray((np.clip(alpha, 0, 1) * 255).astype(np.uint8), "L")
    if a.size != (w, h):
        a = a.resize((w, h), Image.BILINEAR)
    actor = _dilate(np.asarray(a) > 5, grow)
    return Image.fromarray(np.where(actor, 0, 255).astype(np.uint8), "L")


# ------------------------------------------------------------ stage space
def _fit_floor(points, up, rng_seed=1):
    """RANSAC plane among the solved points whose normal is within 25
    degrees of `up`; the one with most support. Returns (normal, d,
    inliers, threshold) with normal . x + d = 0, normal pointing up."""
    P = np.asarray(points, dtype=np.float64)
    if len(P) < 30:
        return None
    c = np.median(P, axis=0)
    spread = np.median(np.linalg.norm(P - c, axis=1))
    thr = max(1e-9, 0.01 * spread)
    rng = np.random.default_rng(rng_seed)
    best = (0, None)
    cos_lim = math.cos(math.radians(25))
    for _ in range(1500):
        i = rng.choice(len(P), 3, replace=False)
        n = np.cross(P[i[1]] - P[i[0]], P[i[2]] - P[i[0]])
        ln = np.linalg.norm(n)
        if ln < 1e-12:
            continue
        n /= ln
        if abs(n @ up) < cos_lim:
            continue
        d = -n @ P[i[0]]
        inl = np.abs(P @ n + d) < thr
        cnt = int(inl.sum())
        if cnt > best[0]:
            best = (cnt, inl)
    if best[1] is None:
        return None
    Q = P[best[1]]
    m = Q.mean(axis=0)
    _, _, vt = np.linalg.svd(Q - m)
    n = vt[2]
    if n @ up < 0:
        n = -n
    d = -n @ m
    inl = np.abs(P @ n + d) < thr
    return n, d, int(inl.sum()), thr


def _stage_transform(frames, points):
    """COLMAP world -> stage: Y up = floor normal, floor at 0, origin where
    frame 1's view meets the floor, frame 1 looking down -Z."""
    Rs = [np.asarray(f["R_cam_from_world"]) for f in frames]
    Cs = np.array([f["center"] for f in frames])
    up0 = -np.mean([R[1] for R in Rs], axis=0)       # camera y is down
    up0 /= np.linalg.norm(up0)
    pts = np.array([p[:3] for p in points]) if points else np.zeros((0, 3))
    fl = _fit_floor(pts, up0) if len(pts) else None
    if fl is not None:
        n, d, inliers, thr = fl
    else:
        # no level plane with support: assume the lowest points are floor
        n = up0
        if len(pts):
            d = -float(np.percentile(pts @ n, 2))
        else:
            d = -(float((Cs @ n).min()) - 1.0)
        inliers, thr = 0, 0.0
    if np.mean(Cs @ n + d) < 0:                       # cameras above the floor
        n, d = -n, -d
    C0, R0 = Cs[0], Rs[0]
    fwd = R0[2]                                       # camera +z in world
    denom = fwd @ n
    origin = None
    if denom < -1e-6:
        t = -(C0 @ n + d) / denom
        hit = C0 + t * fwd
        if t > 0 and np.linalg.norm(hit - C0) < 50 * max(1e-9, abs(C0 @ n + d)):
            origin = hit
    if origin is None:
        origin = C0 - (C0 @ n + d) * n                # straight below camera 1
    back = -(fwd - (fwd @ n) * n)
    if np.linalg.norm(back) < 1e-6:
        back = np.cross(n, R0[0])
    back /= np.linalg.norm(back)
    x_ax = np.cross(n, back)
    M = np.stack([x_ax, n, back])                     # rows = stage axes in COLMAP world
    return {"M": M, "origin": origin, "floor_normal": n, "floor_d": float(d),
            "floor_inliers": int(inliers), "floor_threshold": float(thr),
            "floor_found": fl is not None}


def _quat_from_matrix(R):
    """[x, y, z, w] for a rotation matrix (columns = rotated axes)."""
    m = np.asarray(R, dtype=np.float64)
    tr = m[0, 0] + m[1, 1] + m[2, 2]
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        w = 0.25 * s
        x = (m[2, 1] - m[1, 2]) / s
        y = (m[0, 2] - m[2, 0]) / s
        z = (m[1, 0] - m[0, 1]) / s
    elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = math.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2]) * 2
        w = (m[2, 1] - m[1, 2]) / s
        x = 0.25 * s
        y = (m[0, 1] + m[1, 0]) / s
        z = (m[0, 2] + m[2, 0]) / s
    elif m[1, 1] > m[2, 2]:
        s = math.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2]) * 2
        w = (m[0, 2] - m[2, 0]) / s
        x = (m[0, 1] + m[1, 0]) / s
        y = 0.25 * s
        z = (m[1, 2] + m[2, 1]) / s
    else:
        s = math.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1]) * 2
        w = (m[1, 0] - m[0, 1]) / s
        x = (m[0, 2] + m[2, 0]) / s
        y = (m[1, 2] + m[2, 1]) / s
        z = 0.25 * s
    q = np.array([x, y, z, w])
    return (q / np.linalg.norm(q)).tolist()


# ------------------------------------------------------------ the actor (v3)
def _undistort(xd, yd, k):
    """SIMPLE_RADIAL: distorted = x (1 + k r^2). Fixed-point inverse."""
    x, y = xd, yd
    for _ in range(10):
        f = 1.0 + k * (x * x + y * y)
        x, y = xd / f, yd / f
    return x, y


def _pieces(m):
    """v5: the connected pieces of a bool mask as (labels, count), or None
    when neither OpenCV nor SciPy is there (then the whole matte is used)."""
    try:
        import cv2
        n, lab = cv2.connectedComponents(m.astype(np.uint8), connectivity=8)
        return lab, int(n) - 1
    except Exception:
        pass
    try:
        from scipy import ndimage
        lab, n = ndimage.label(m, structure=np.ones((3, 3), dtype=int))
        return lab, int(n)
    except Exception:
        return None


def _actor_piece(m, prev, reach=0.12):
    """v5: the actor on one frame: the biggest piece of the matte that does
    not touch the frame edge (a lamp, a stand or a cable keyed with him
    touches it; so does a person cut off by the frame). Of pieces nearly as
    big, the one nearest last frame's pick, so two people do not swap.
    Returns (mask or None, centre, pieces left out, how)."""
    got = _pieces(m)
    if got is None:
        return m, None, 0, "whole matte (no OpenCV or SciPy for pieces)"
    lab, n = got
    if n == 0:
        return None, None, 0, ""
    h, w = m.shape
    areas = np.bincount(lab.ravel(), minlength=n + 1)
    edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])).tolist())
    small = 0.002 * h * w
    cands = [k for k in range(1, n + 1) if areas[k] >= small and k not in edge]
    dropped = sum(1 for k in range(1, n + 1) if k in edge and areas[k] >= small)
    if not cands:
        return None, None, dropped, ""
    big = max(areas[k] for k in cands)
    near = [k for k in cands if areas[k] >= 0.6 * big]
    cent = {}
    for k in near:
        ys, xs = np.nonzero(lab == k)
        cent[k] = (float(xs.mean()), float(ys.mean()))
    if prev is not None:
        # v7 (2026-11-01: the marker jumped to another person when the first
        # was cut off by the frame edge): once someone is picked, stay on them. The
        # piece nearest last pick, and only if it is near: with him cut off
        # by the edge, the frame is skipped instead of measuring her.
        for k in cands:
            if k not in cent:
                ys, xs = np.nonzero(lab == k)
                cent[k] = (float(xs.mean()), float(ys.mean()))
        pick = min(cands, key=lambda k: (cent[k][0] - prev[0]) ** 2 + (cent[k][1] - prev[1]) ** 2)
        if math.hypot(cent[pick][0] - prev[0], cent[pick][1] - prev[1]) > reach * w:
            return None, None, dropped, ""
    else:
        pick = max(near, key=lambda k: areas[k])
    return lab == pick, cent[pick], dropped, "one person, followed from frame to frame"


def _measure_actor(done, res, n, d, sw, sh):
    """Per solved frame: the actor's floor spot P (COLMAP world) and his
    height h above it (along the floor normal n; floor n.x + d = 0).

    Foot: the lowest rows of his matte, cast onto the floor. Head: the top
    rows, as the point on that ray closest to the vertical through P (a
    hunched or leaning person's head is not straight above the feet). A
    frame where the matte touches the top or bottom edge is skipped: part
    of him is out of shot. Returns a list of (frame, P, h) and notes."""
    cam = list(res["cameras"].values())[0]
    f, cx, cy = cam["params"][0], cam["params"][1], cam["params"][2]
    k = cam["params"][3] if len(cam["params"]) > 3 else 0.0
    by_idx = {int(fr["name"].split("_")[1].split(".")[0]): fr for fr in res["frames"]}
    n_keyed = int(done.get("frames") or 0)
    out, edge, empty = [], 0, 0
    prev = None          # v5: last frame's pick
    since = 0            # v7: frames since he was last measured
    dropped_frames = 0   # v5: frames where something at the edge was left out
    how = ""

    def ray(R, u, v):
        x, y = _undistort((u - cx) / f, (v - cy) / f, k)
        dv = R.T @ np.array([x, y, 1.0])
        return dv / np.linalg.norm(dv)

    src = _scaled_frames(done["cutout"], sw, sh, n_keyed, "gbrapf32le", 4, "<f4")
    try:
        for i, a in enumerate(src):
            fr = by_idx.get(i)
            if fr is None:
                continue
            m = a[3] > 0.5
            if not m.any():
                empty += 1
                continue
            # v5: only the actor's own piece of the matte
            # v7: the further he may have walked since last seen
            m, c, dropped, h_ = _actor_piece(m, prev, 0.12 + 0.01 * min(30, since))
            since += 1
            if dropped:
                dropped_frames += 1
            if m is None:
                edge += 1
                continue
            how = h_ or how
            rows = np.where(m.any(axis=1))[0]
            if len(rows) < 10:
                empty += 1
                continue
            top, bot = int(rows[0]), int(rows[-1])
            if top <= 1 or bot >= sh - 2:
                edge += 1
                continue
            prev = c
            since = 0
            band = max(2, int(0.02 * (bot - top)))
            ub = float(np.where(m[bot - band:bot + 1].any(axis=0))[0].mean()) + 0.5
            ut = float(np.where(m[top:top + band + 1].any(axis=0))[0].mean()) + 0.5
            R = np.asarray(fr["R_cam_from_world"])
            C = np.asarray(fr["center"])
            db = ray(R, ub, bot + 1.0)
            den = float(n @ db)
            if den >= -1e-9:
                continue
            tb = -(float(n @ C) + d) / den
            if tb <= 0:
                continue
            P = C + tb * db
            dt = ray(R, ut, float(top))
            w0 = C - P
            b, dd, e = float(dt @ n), float(dt @ w0), float(n @ w0)
            den2 = 1.0 - b * b
            if den2 < 1e-9:
                continue
            s = (b * e - dd) / den2
            h = (e - b * dd) / den2
            if s <= 0 or h <= 0:
                continue
            out.append((i, P, float(h)))
    finally:
        src.close()
    notes = []
    if how:
        notes.append("actor measured on the %s" % how)
    if dropped_frames:
        notes.append("%d frames: pieces of the matte touching the frame edge (keyed set "
                     "pieces, or someone cut off) were left out of the actor" % dropped_frames)
    if edge:
        notes.append("%d frames skipped: no piece of the matte clear of the frame edge" % edge)
    if empty:
        notes.append("%d frames with no actor in the matte" % empty)
    return out, notes


def _finish_stage(res, st, actor):
    """Everything in stage space. v3: origin on the actor's first floor spot
    when he was measured; otherwise where frame 1's view meets the floor."""
    M = st["M"]
    origin = st["origin"]
    if actor:
        origin = np.asarray(actor[0][1])
    out_frames = []
    for fr in res["frames"]:
        R = np.asarray(fr["R_cam_from_world"])
        c = np.asarray(fr["center"])
        Rcw = R.T                                   # columns: cam x, y, z in world
        right, down, fwd = Rcw[:, 0], Rcw[:, 1], Rcw[:, 2]
        basis = np.stack([M @ right, M @ (-down), M @ (-fwd)], axis=1)
        out_frames.append({
            "frame": int(fr["name"].split("_")[1].split(".")[0]),
            "center_stage": (M @ (c - origin)).tolist(),
            "three_quaternion": _quat_from_matrix(basis),
            "three_basis_columns": basis.tolist(),
            "R_cam_from_world_colmap": fr["R_cam_from_world"],
            "center_colmap": fr["center"],
        })
    pts = res["points"]
    step = max(1, len(pts) // 5000)
    pts_stage = [((M @ (np.asarray(p[:3]) - origin)).tolist() + p[3:6])
                 for p in pts[::step]]
    actor_out = None
    if actor:
        hs = np.array([a[2] for a in actor])
        # tallest frame from a 5-frame running median, so one bad matte
        # frame cannot set the scale
        sm = np.array([np.median(hs[max(0, j - 2):j + 3]) for j in range(len(hs))])
        j = int(np.argmax(sm))
        per = []
        for fi, P, h in actor:
            q = M @ (np.asarray(P) - origin)
            per.append([int(fi), round(float(q[0]), 6), round(float(q[2]), 6), round(h, 6)])
        actor_out = {
            "method": "matte lowest point on the solved floor; top of the matte "
                      "above it; per-frame heights in stage units",
            "frames_measured": len(actor),
            "tallest_frame": int(actor[j][0]),
            "tallest_height": float(sm[j]),
            "median_height": float(np.median(hs)),
            "per_frame": per,
        }
    return origin, out_frames, pts_stage, actor_out


# ------------------------------------------------------------ preview
def _draw_dot(img, x, y, col, r=1):
    h, w = img.shape[:2]
    x0, x1 = max(0, int(x) - r), min(w, int(x) + r + 1)
    y0, y1 = max(0, int(y) - r), min(h, int(y) + r + 1)
    if x0 < x1 and y0 < y1:
        img[y0:y1, x0:x1] = col


def _preview(solve_dir, solve, res, pw=768):
    import torch
    from PIL import Image
    ph = int(round(pw * 9 / 16))
    panels = []
    # 1. frame 1 with the solved points drawn where the solve says they are
    f0 = res["frames"][0]
    imgp = os.path.join(solve_dir, "images", f0["name"])
    cam = list(res["cameras"].values())[0]
    if os.path.isfile(imgp):
        im = Image.open(imgp).convert("RGB")
        sw, sh = im.size
        base = np.asarray(im.resize((pw, ph), Image.BILINEAR)).astype(np.float32) / 255.0
        R = np.asarray(f0["R_cam_from_world"])
        t = np.asarray(f0["t_cam_from_world"])
        f, cx, cy = cam["params"][0], cam["params"][1], cam["params"][2]
        k = cam["params"][3] if len(cam["params"]) > 3 else 0.0
        P = np.array([p[:3] for p in res["points"]])
        if len(P):
            X = P @ R.T + t
            ok = X[:, 2] > 1e-6
            x, y = X[ok, 0] / X[ok, 2], X[ok, 1] / X[ok, 2]
            r2 = x * x + y * y
            u = (f * x * (1 + k * r2) + cx) * pw / sw
            v = (f * y * (1 + k * r2) + cy) * ph / sh
            base = base * 0.7
            # points hidden behind the actor are left out, so nothing seems
            # to be tracked on him (his mask is black)
            mp = os.path.join(solve_dir, "masks", os.path.splitext(f0["name"])[0] + ".png")
            keep = None
            if os.path.isfile(mp):
                keep = np.asarray(Image.open(mp).convert("L").resize((pw, ph))) > 127
            for a, b in zip(u, v):
                if keep is not None:
                    ia, ib = int(a), int(b)
                    if 0 <= ia < pw and 0 <= ib < ph and not keep[ib, ia]:
                        continue
                _draw_dot(base, a, b, (0.2, 1.0, 0.3), 1)
        panels.append(base)
    # 2. top-down plan: points grey, camera path red, frame 1 green
    plan = np.full((ph, pw, 3), 0.08, dtype=np.float32)
    cams = np.array([fr["center_stage"] for fr in solve["frames"]])
    pts = np.array(solve["points_stage"])[:, :3] if solve["points_stage"] else np.zeros((0, 3))
    allxz = np.concatenate([cams[:, [0, 2]], pts[:, [0, 2]]]) if len(pts) else cams[:, [0, 2]]
    lo = np.percentile(allxz, 2, axis=0)
    hi = np.percentile(allxz, 98, axis=0)
    lo = np.minimum(lo, cams[:, [0, 2]].min(0))
    hi = np.maximum(hi, cams[:, [0, 2]].max(0))
    s = min((pw - 40) / max(1e-9, float(hi[0] - lo[0])),
            (ph - 40) / max(1e-9, float(hi[1] - lo[1])))
    ox = (pw - (hi[0] - lo[0]) * s) / 2.0
    oz = (ph - (hi[1] - lo[1]) * s) / 2.0

    # a floor plan seen from above, camera side at the bottom looking in
    # (stage -Z is up the picture)
    def to_px(xz):
        return (ox + (xz[..., 0] - lo[0]) * s, oz + (xz[..., 1] - lo[1]) * s)
    if len(pts):
        u, v = to_px(pts[:, [0, 2]])
        for a, b in zip(u, v):
            _draw_dot(plan, a, b, (0.45, 0.45, 0.45), 0)
    # v3: the actor's floor spots in yellow (the origin is his first one)
    act = (solve.get("actor") or {}).get("per_frame") or []
    if act:
        au, av = to_px(np.array([[p[1], p[2]] for p in act]))
        for a, b in zip(au, av):
            _draw_dot(plan, a, b, (1.0, 0.85, 0.2), 1)
    u, v = to_px(cams[:, [0, 2]])
    for a, b in zip(u, v):
        _draw_dot(plan, a, b, (1.0, 0.25, 0.2), 1)
    _draw_dot(plan, u[0], v[0], (0.2, 1.0, 0.3), 4)
    ou, ov = to_px(np.array([0.0, 0.0]))
    _draw_dot(plan, ou, ov, (1.0, 1.0, 1.0), 3)
    panels.append(plan)
    return torch.from_numpy(np.stack(panels)).float()


# ============================================================ the node
class OnSetStudioColmapSolve:
    CATEGORY = "On-Set Studio/Footage"
    RETURN_TYPES = ("STRING", "IMAGE", "STRING")
    RETURN_NAMES = ("solve_folder", "preview", "report")
    FUNCTION = "solve"
    OUTPUT_NODE = True
    DESCRIPTION = ("Solves the real camera of a keyed green screen clip from "
                   "its markers and set. Wire result_folder from CorridorKey.")

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "ck_result_folder": ("STRING", {"default": "", "tooltip":
                    "Wire result_folder from CorridorKey: Key a Clip. The "
                    "clip and the actor's matte come from there."}),
                "colmap_folder": ("STRING", {"default": DEFAULT_FOLDER, "tooltip":
                    "v8. The folder COLMAP was set up in: it holds a venv with "
                    "pycolmap and numpy. See the README, 'Optional: footage "
                    "tools'."}),
                "lens_mm": ("FLOAT", {"default": 50.0, "min": 0.0, "max": 1200.0,
                    "step": 0.5, "tooltip": "The lens on the camera, as a starting "
                    "point. 0 = unknown: common lenses are tried (one full solve "
                    "each, so several times longer). A given lens that looks "
                    "wrong gets the same treatment."}),
                "sensor_width_mm": ("FLOAT", {"default": 35.6, "min": 4.0,
                    "max": 80.0, "step": 0.1, "tooltip": "Width of the sensor "
                    "area that recorded the picture. 35.6 = Sony FX3 full "
                    "width (its 4264x2408 recording)."}),
                "refine_lens": ("BOOLEAN", {"default": True, "tooltip":
                    "On (v5): every frame is placed with the lens held; a lens "
                    "that looks wrong (or lens_mm 0) has common lenses tried "
                    "instead, and the best is fine-tuned. Off: lens_mm is "
                    "held exactly. The report lists what happened."}),
                "solve_long_edge": ("INT", {"default": 1024, "min": 320,
                    "max": 4096, "step": 32, "tooltip": "Frames are shrunk to "
                    "this for the solve. Bigger = slower, rarely better."}),
                "every_nth": ("INT", {"default": 1, "min": 1, "max": 20, "tooltip":
                    "1 = every frame. 2 halves the time; On-Set fills the "
                    "frames between."}),
                "matte_grow": ("INT", {"default": 12, "min": 0, "max": 64,
                    "tooltip": "Pixels (at solve size) added around the actor "
                    "so motion blur at his edges is ignored too."}),
                "rerun": ("BOOLEAN", {"default": False}),
            },
        }

    @classmethod
    def IS_CHANGED(cls, ck_result_folder="", rerun=False, **kw):
        if rerun:
            return float("nan")
        p = os.path.join(_clean_path(ck_result_folder), "done.json")
        try:
            st = os.stat(p)
        except OSError:
            return "missing"
        kw.pop("colmap_folder", None)
        return hashlib.sha256(json.dumps([p, st.st_mtime, kw], sort_keys=True,
                                         default=str).encode()).hexdigest()

    def solve(self, ck_result_folder, colmap_folder, lens_mm, sensor_width_mm,
              refine_lens, solve_long_edge, every_nth, matte_grow, rerun):
        t0 = time.time()
        report = ["COLMAP camera solve %s" % MODULE_VERSION]
        ckdir = _clean_path(ck_result_folder)
        dpath = os.path.join(ckdir, "done.json")
        if not os.path.isfile(dpath):
            raise RuntimeError("no CorridorKey result in %s (wire result_folder "
                               "from CorridorKey: Key a Clip)" % (ckdir or "(empty)"))
        with open(dpath, "r", encoding="utf-8") as f:
            done = json.load(f)
        # v8: everything missing in one message
        folder, py, problems = _colmap_problems(colmap_folder)
        C.stop_if(problems + C.missing_tools("ffmpeg", "ffprobe"),
                  "COLMAP: Solve Camera")
        clip = done["clip"]
        if not os.path.isfile(clip):
            raise RuntimeError("the keyed clip is no longer at %s" % clip)

        settings = {"lens_mm": lens_mm, "sensor_width_mm": sensor_width_mm,
                    "refine_lens": refine_lens, "solve_long_edge": solve_long_edge,
                    "every_nth": every_nth, "matte_grow": matte_grow}
        key = hashlib.sha256(json.dumps({"k": CACHE_KEY, "ck": ckdir.lower(),
                                         "created": done.get("created"),
                                         "settings": settings},
                                        sort_keys=True).encode()).hexdigest()
        stem = re.sub(r"[^\w\-]+", "_", os.path.splitext(os.path.basename(clip))[0])[:60]
        sdir = os.path.join(_output_root(), "%s_%s" % (stem, key[:8]))
        spath = os.path.join(sdir, "solve.json")
        if os.path.isfile(spath) and not rerun:
            with open(spath, "r", encoding="utf-8") as f:
                solve = json.load(f)
            with open(os.path.join(sdir, "work", "result.json"), "r", encoding="utf-8") as f:
                res = json.load(f)
            report.append("saved solve reused (%s): %s" % (solve.get("created"), sdir))
            report.append(solve.get("summary", ""))
            if "actor" not in solve:
                # v3: a v1/v2 solve gains the actor measurement and the new
                # origin without solving again (the stage axes come out the
                # same: the floor fit is seeded)
                ss = solve.get("solve_size") or [0, 0]
                st = _stage_transform(res["frames"], res["points"])
                act, anotes = _measure_actor(done, res, st["floor_normal"],
                                             st["floor_d"], int(ss[0]), int(ss[1]))
                origin, ofr, pst, aout = _finish_stage(res, st, act)
                solve["frames"], solve["points_stage"], solve["actor"] = ofr, pst, aout
                solve["stage"]["colmap_origin"] = origin.tolist()
                solve["stage"]["convention"] = STAGE_CONVENTION
                solve["module_upgraded"] = MODULE_VERSION
                with open(spath, "w", encoding="utf-8") as f:
                    json.dump(solve, f)
                report.append("upgraded to %s: %s" % (MODULE_VERSION, _actor_line(aout, solve)))
                report.extend(anotes)
                for nm in ("preview_frame1.png", "preview_plan.png"):
                    try:
                        os.remove(os.path.join(sdir, nm))
                    except OSError:
                        pass
            else:
                report.append(_actor_line(solve.get("actor"), solve))
            text = "\n".join(report)
            _log(text.replace("\n", " | "))
            pv = _preview(sdir, solve, res)
            _save_previews(sdir, pv, only_missing=True)
            return (sdir, pv, text)
        if os.path.isdir(sdir):
            old = "%s_old_%s" % (sdir, time.strftime("%Y%m%d_%H%M%S"))
            os.rename(sdir, old)
            report.append("previous solve moved to %s" % old)
        img_dir = os.path.join(sdir, "images")
        mask_dir = os.path.join(sdir, "masks")
        work = os.path.join(sdir, "work")
        for d in (img_dir, mask_dir, work):
            os.makedirs(d, exist_ok=True)

        # ---------------------------------------------- 1. frames and masks
        pr = C.probe(clip)
        W, H = pr["width"], pr["height"]
        n_keyed = int(done.get("frames") or 0)
        s = solve_long_edge / float(max(W, H))
        sw = max(32, int(round(W * s / 2)) * 2)
        sh = max(32, int(round(H * s / 2)) * 2)
        colour = (done.get("settings") or {}).get("input_colour", "")
        log = colour.startswith("S-Log3")
        gamut = "sgamut3" if colour == "S-Log3 / S-Gamut3" else "sgamut3cine"
        picks = list(range(0, n_keyed, every_nth))
        pbar = _progress(len(picks))
        alpha_src = _scaled_frames(done["cutout"], sw, sh, n_keyed, "gbrapf32le", 4, "<f4")
        alpha_iter = (a[3] for a in alpha_src)
        if log:
            conv = C.LogConverter(gamut, pr["matrix"])
            src = _scaled_frames(clip, sw, sh, n_keyed, "yuv444p16le", 3, "<u2")

            def frames():
                for y in src:
                    yield C.linear_to_display(conv(y[0], y[1], y[2]))
        else:
            src = _scaled_frames(clip, sw, sh, n_keyed, "gbrpf32le", 3, "<f4")

            def frames():
                for g in src:
                    yield np.clip(np.stack([g[2], g[0], g[1]], axis=-1), 0.0, 1.0)
        written = 0
        actor_cover = []
        try:
            for i, (rgb, alpha) in enumerate(zip(frames(), alpha_iter)):
                if i % every_nth:
                    continue
                name = "frame_%06d" % i
                _resize_rgb(rgb, sw, sh).save(os.path.join(img_dir, name + ".jpg"), quality=95)
                m = _mask_from_alpha(alpha, sw, sh, matte_grow)
                actor_cover.append(1.0 - np.asarray(m).mean() / 255.0)
                # COLMAP 3.13+ looks for frame.png, older versions for
                # frame.jpg.png; both are written so any version finds it
                m.save(os.path.join(mask_dir, name + ".png"))
                m.save(os.path.join(mask_dir, name + ".jpg.png"))
                written += 1
                if pbar is not None:
                    pbar.update_absolute(written, len(picks))
                if _interrupted():
                    _raise_interrupt()
        finally:
            src.close()
            alpha_src.close()
        t_prep = time.time() - t0
        if written < 3:
            raise RuntimeError("only %d frames could be prepared" % written)
        report.append("clip %s: %d keyed frames, %d solved from (every %d) at %dx%d; "
                      "actor masked out (%.0f%% of the frame on average)"
                      % (os.path.basename(clip), n_keyed, written, every_nth, sw, sh,
                         100.0 * float(np.mean(actor_cover))))

        # ---------------------------------------------- 2. COLMAP
        # v5: lens_mm 0 = unknown (the worker tries a ladder of lenses)
        focal_px = lens_mm / sensor_width_mm * sw if lens_mm > 0 else 0.0
        job = {"work_dir": work, "images_dir": img_dir, "masks_dir": mask_dir,
               "width": sw, "height": sh, "focal_px": focal_px,
               "refine_focal": bool(refine_lens),
               "lens_mode": "auto" if refine_lens else "held", "overlap": 15}
        jpath = os.path.join(work, "job.json")
        with open(jpath, "w", encoding="utf-8") as f:
            json.dump(job, f, indent=2)
        log_path = os.path.join(sdir, "colmap_log.txt")
        _log("running COLMAP: %s %s" % (py, WORKER))
        code, lines = _run_worker([py, WORKER, jpath], _child_env(0), log_path, written)
        rpath = os.path.join(work, "result.json")
        if code != 0 or not os.path.isfile(rpath):
            tail = "\n".join(lines[-12:])
            raise RuntimeError("COLMAP stopped (exit %s):\n%s\nFull log: %s"
                               % (code, tail, log_path))
        with open(rpath, "r", encoding="utf-8") as f:
            res = json.load(f)

        # ---------------------------------------------- 3. stage space
        st = _stage_transform(res["frames"], res["points"])
        M = st["M"]
        cam = list(res["cameras"].values())[0]
        fpx = cam["focal_px"]
        k1 = cam["params"][3] if len(cam["params"]) > 3 else 0.0
        act, anotes = _measure_actor(done, res, st["floor_normal"], st["floor_d"], sw, sh)
        origin, out_frames, pts_stage, actor_out = _finish_stage(res, st, act)
        got = set(f["frame"] for f in out_frames)
        missing = [i for i in picks if i not in got]
        heights = [f["center_stage"][1] for f in out_frames]
        mm_equiv = fpx / sw * sensor_width_mm
        fov_h = math.degrees(2 * math.atan(sw / 2.0 / fpx))
        reg = len(out_frames)
        verdict = ("good" if reg == written and res["mean_reprojection_error_px"] < 1.0
                   else "usable" if reg >= 0.9 * written and res["mean_reprojection_error_px"] < 2.0
                   else "poor")
        summary = ("%s: %d of %d frames placed, mean error %.2f px, %d points; "
                   "lens %.1f mm (%s), %.1f deg across; floor %s"
                   % (verdict.upper(), reg, written, res["mean_reprojection_error_px"],
                      res["num_points"], mm_equiv,
                      ("you gave %.1f" % lens_mm) if lens_mm > 0 else "not given", fov_h,
                      ("found (%d points)" % st["floor_inliers"]) if st["floor_found"]
                      else "NOT found, a level estimate was used"))
        report.append(summary)
        # v4: the lens warnings (see the header)
        lens_notes = []
        if not refine_lens and abs(k1) > 0.05:
            lens_notes.append(
                "WARNING: the lens was held at %.1f mm and COLMAP needed a large "
                "lens distortion (k1 %.3f) to make it fit. That is the sign of a "
                "wrong lens_mm. Tick refine_lens and run again (rerun)."
                % (lens_mm, k1))
        if refine_lens and lens_mm > 0 and abs(mm_equiv - lens_mm) > 0.1 * lens_mm:
            lens_notes.append(
                "NOTE: the solve found a %.1f mm lens, not the %.1f mm given "
                "(%+.0f%%). On-Set uses the solved lens; check the camera's "
                "real lens and crop if this is unexpected."
                % (mm_equiv, lens_mm, 100.0 * (mm_equiv - lens_mm) / lens_mm))
        if abs(k1) > 0.1:
            lens_notes.append(
                "NOTE: strong lens distortion (k1 %.3f). On-Set renders an "
                "undistorted lens, so the world may drift against the plate "
                "toward the frame edges." % k1)
        report.extend(lens_notes)
        report.extend(_lens_lines(res, sw, sensor_width_mm))  # v5: how the lens was found
        if len(res.get("models", [])) > 1:
            report.append("COLMAP made %d separate pieces; the biggest was used: %s"
                          % (len(res["models"]), ", ".join("%d frames" % m["images"]
                                                          for m in res["models"])))
        if missing:
            report.append("frames not placed: %s" % _ranges(missing))
        report.append("camera height above the floor: %.3f to %.3f (COLMAP units, "
                      "no real scale yet)" % (min(heights), max(heights)))
        report.extend(anotes)
        report.append("time: frames %.0f s, features %.0f s, matching %.0f s, "
                      "solve %.0f s" % (t_prep, res["seconds"]["features"],
                                         res["seconds"]["matching"], res["seconds"]["solve"]))

        solve = {
            "module": MODULE_VERSION, "worker": res.get("worker"),
            "pycolmap": res.get("pycolmap"),
            "created": time.strftime("%Y-%m-%d %H:%M:%S"),
            "summary": summary, "verdict": verdict,
            "source": {"ck_result_folder": ckdir, "clip": clip,
                       "fps": done.get("fps"), "fps_text": done.get("fps_text"),
                       "clip_width": W, "clip_height": H,
                       "frames_keyed": n_keyed},
            "settings": settings,
            "solve_size": [sw, sh],
            "lens": {"prior_mm": lens_mm, "sensor_width_mm": sensor_width_mm,
                     "focal_px_at_solve_size": fpx, "focal_mm": mm_equiv,
                     "fov_horizontal_deg": fov_h,
                     "fov_vertical_deg": math.degrees(2 * math.atan(sh / 2.0 / fpx)),
                     "radial_k1": k1, "refined": bool(refine_lens),
                     "notes": lens_notes},
            "quality": {"frames_solved_from": written, "frames_placed": reg,
                        "frames_missing": missing,
                        "mean_reprojection_error_px": res["mean_reprojection_error_px"],
                        "points": res["num_points"], "models": res.get("models")},
            "stage": {
                "convention": STAGE_CONVENTION,
                "scale": "unknown: COLMAP units. Set it in On-Set with a known size "
                         "(the actor's height).",
                "floor_found": st["floor_found"],
                "floor_points": st["floor_inliers"],
                "colmap_to_stage_rotation_rows": M.tolist(),
                "colmap_origin": origin.tolist(),
            },
            "frames": out_frames,
            "points_stage": pts_stage,
            "actor": actor_out,
        }
        report.append(_actor_line(actor_out, solve))
        # v5: a POOR solve says why
        why = _why_poor(solve)
        solve["why"] = why
        if verdict == "poor" and why:
            report.append("POOR because:")
            report.extend("  - " + w for w in why)
        solve["lens"]["choice"] = res.get("lens_choice")
        with open(spath, "w", encoding="utf-8") as f:
            json.dump(solve, f)
        report.append("saved: %s (%.0f s in all)" % (sdir, time.time() - t0))
        text = "\n".join(report)
        with open(os.path.join(sdir, "report.txt"), "w", encoding="utf-8") as f:
            f.write(text + "\n")
        _log(text.replace("\n", " | "))
        pv = _preview(sdir, solve, res)
        _save_previews(sdir, pv)
        return (sdir, pv, text)


STAGE_CONVENTION = ("Y up, floor at Y = 0, origin on the actor's floor spot in the "
                    "first frame he was measured (else where frame 1's view meets "
                    "the floor), frame 1 looks down -Z; three.js camera axes (x "
                    "right, y up, looking down -z)")


def _actor_line(a, solve):
    """One report line: what the actor measured, and the camera height that
    gives with the X/Y Bot as the ruler (182 cm x 93%, On-Set's defaults)."""
    if not a:
        return ("actor NOT measured (no usable matte frames): On-Set will need a "
                "typed scale")
    hs = [f["center_stage"][1] for f in solve.get("frames", [])]
    ref = 182.0 * 0.93
    cm = ref / max(1e-9, a["tallest_height"])
    return ("actor measured on %d frames, tallest at frame %d (%.3f units); with "
            "that frame at %.0f cm (182 cm model x 93%%), the camera sat %.0f to "
            "%.0f cm high" % (a["frames_measured"], a["tallest_frame"],
                              a["tallest_height"], ref, min(hs) * cm, max(hs) * cm)
            if hs else "actor measured")


def _lens_lines(res, sw, sensor_w):
    """v5: one line on how the lens was found, and the rounds."""
    lc = res.get("lens_choice") or {}
    if not lc:
        return []
    mm = lambda px: px / float(sw) * sensor_w
    out = ["lens: %s" % lc.get("used", "?")]
    if lc.get("ladder"):
        out.append("  lenses tried (every frame each): " + "; ".join(
            "%.0f mm %d/%d frames%s" % (
                l["mm_full_frame"], l["frames"], l["of"],
                (", k1 %.3f, %.2f px" % (l["k1"], l["error_px"])) if l.get("k1") is not None else "")
            for l in lc["ladder"]))
    for r in lc.get("rounds") or []:
        if "focal_px" not in r:
            continue
        out.append("  round %d %s: %.1f mm, %s frames, k1 %.3f, error %s px" % (
            r.get("round", 0), r.get("how", ""), mm(r["focal_px"]), r.get("frames", "?"),
            r.get("k1", 0.0), ("%.2f" % r["error_px"]) if "error_px" in r else "-"))
    return out


def _why_poor(solve):
    """v5: the reasons a solve is not GOOD, in plain words."""
    why = []
    q = solve.get("quality") or {}
    placed, total = int(q.get("frames_placed") or 0), int(q.get("frames_solved_from") or 0)
    if total and placed < total:
        if placed <= max(3, 0.1 * total):
            why.append("only %d of %d frames were placed: COLMAP could not build on its "
                       "first frames (too little camera movement between frames, too few "
                       "marks it can follow, or a wrong lens). Try a bigger solve_long_edge, "
                       "or lens_mm 0 to let it find the lens." % (placed, total))
        else:
            why.append("%d of %d frames were not placed; On-Set fills them in from the "
                       "nearest placed frame" % (total - placed, total))
    err = float(q.get("mean_reprojection_error_px") or 0)
    if err >= 1.0:
        why.append("mean error %.2f px (good is under 1 px)" % err)
    pts = int(q.get("points") or 0)
    if 0 < pts < 200:
        why.append("only %d points: the set had little the solve could follow" % pts)
    models = q.get("models") or []
    if len(models) > 1:
        why.append("COLMAP made %d separate pieces; only the biggest (%s frames) was used"
                   % (len(models), models[0].get("images", "?")))
    if not (solve.get("stage") or {}).get("floor_found", True):
        why.append("no floor found among the points; a level guess was used")
    why.extend((solve.get("lens") or {}).get("notes") or [])
    if not solve.get("actor"):
        why.append("the actor was not measured, so there is no ruler (On-Set takes it "
                   "from the stand-in bodies, or type a scale)")
    return why


def _ranges(nums):
    out, start, prev = [], None, None
    for n in nums:
        if start is None:
            start = prev = n
        elif n == prev + 1:
            prev = n
        else:
            out.append(str(start) if start == prev else "%d-%d" % (start, prev))
            start = prev = n
    if start is not None:
        out.append(str(start) if start == prev else "%d-%d" % (start, prev))
    return ", ".join(out)


NODE_CLASS_MAPPINGS = {"OnSetStudioColmapSolve": OnSetStudioColmapSolve}
NODE_DISPLAY_NAME_MAPPINGS = {"OnSetStudioColmapSolve": "On-Set Studio -- COLMAP: Solve Camera"}
