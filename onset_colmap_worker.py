r"""
onset_colmap_worker.py (colmap-worker-v5): the camera solve itself.
ComfyUI never imports this file: nodes.py does not load it, and it is not a
node. The COLMAP Solve node (onset_colmap.py) runs it with the COLMAP
folder's own venv Python (see the README, 'Optional: footage tools'), as a
separate process:

    <COLMAP folder>\venv\Scripts\python.exe onset_colmap_worker.py job.json

v5 (2026-11-27): comments only.
v4 (2026-11-27): first shipped in On-Set Studio (it was colmap-solve-v3
before). The solve is unchanged.

It needs only pycolmap and numpy from that venv. It reads frames and masks
the node already wrote, and writes everything back into the job's folder:

    database.db          COLMAP's features and matches
    sparse_<round>\<n>\  every model COLMAP made (binary), per round
    model_txt\           the chosen model as COLMAP text files
    result.json          the chosen model in plain numbers (the node reads it)

Masks: COLMAP ignores features where a mask is black. The node paints the
keyed actor black, so a moving person cannot pull the solve; the set,
the markers and the static clutter carry it.

v2 (2026-10-31, a test shot: refined from the 50 mm given, the solve
placed 2 of 164 frames and came back with a 95 mm lens; held at 50 mm it
placed all 164 but needed a large lens distortion, the sign of a wrong lens;
and many shots come without camera details):
the lens is found, and may be unknown.
v3 (the next two runs, and a test that showed it): v2 tried common lenses on
a sample of the frames, and COLMAP could not place a sample at all (every
lens 0 frames), so it started from the shortest and let the lens drift; on a
test shot that drift settled 32% short of the true lens with every frame
placed and a small error. A wrong lens can look fine that way. What does
tell them apart is placing EVERY frame with each lens held: the true lens
places them all with the least lens distortion and the lowest error.
  lens_mode "auto" (the node's refine_lens on):
    1. The lens given is placed first, held. If it places under 90% of the
       frames or needs a lens distortion over 0.1 (k1), it looks wrong.
    2. No lens given, or a wrong-looking one: a LADDER of common lenses
       (24, 35, 50, 85 mm on a full frame, then 18 or 135 if the best is at
       an end), each placing every frame held. Best: most frames, then the
       least lens distortion, then the lowest error. Slow (one full solve
       per lens), so it only runs when needed.
    3. Fine-tune: the lens may change once with everything placed; a change
       over 2% is only kept if placing every frame again with it works at
       least as well (at most 3 rounds).
  lens_mode "held" (refine_lens off): the lens given, held; nothing else.
  lens_mode "refined" (the v1 way, kept for comparison): the lens may change
    from the very first frames.
"""

import json
import math
import os
import shutil
import sys
import time

WORKER_VERSION = "colmap-worker-v5"
# common lenses on a full frame (36 mm wide), for a lens nobody gave; the
# ends are only tried when the best is next to them
LADDER_MM = (50.0, 35.0, 85.0, 24.0)  # the middle first: it sets the time limit
LADDER_ENDS = {24.0: 18.0, 85.0: 135.0}
# a held lens that needs more lens distortion than this looks wrong
K1_SUSPECT = 0.1


def say(msg):
    print("[colmap] " + msg, flush=True)


def _k1(cam):
    p = list(cam.params)
    return float(p[3]) if len(p) > 3 else 0.0


def _set_lens(db_path, focal, W, H):
    """The one camera in the database, with this lens as its (held) value."""
    import pycolmap as pc
    db = pc.Database.open(db_path)
    try:
        for cam in db.read_all_cameras():
            cam.params = [float(focal), W / 2.0, H / 2.0, 0.0]
            cam.has_prior_focal_length = True
            db.update_camera(cam)
    finally:
        db.close()


def _map(pc, db, images, out, refine_focal, names=None, threads=0, max_seconds=0):
    """One incremental mapping. Returns (best reconstruction or None,
    sizes [(frames, id)])."""
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out, exist_ok=True)
    opts = pc.IncrementalPipelineOptions()
    opts.ba_refine_focal_length = bool(refine_focal)
    opts.ba_refine_extra_params = True
    opts.ba_refine_principal_point = False
    opts.multiple_models = True
    if names:
        opts.image_names = list(names)
    if threads:
        opts.num_threads = int(threads)
    if max_seconds and max_seconds > 0:
        opts.max_runtime_seconds = int(math.ceil(max_seconds))  # whole seconds
    recs = pc.incremental_mapping(db, images, out, options=opts)
    if not recs:
        return None, []
    sizes = sorted(((r.num_reg_images(), k) for k, r in recs.items()), reverse=True)
    return recs[sizes[0][1]], sizes


def _stats(rec):
    cam = list(rec.cameras.values())[0]
    return {"focal_px": float(cam.mean_focal_length()), "k1": _k1(cam),
            "frames": int(rec.num_reg_images()),
            "error_px": float(rec.compute_mean_reprojection_error()),
            "points": int(len(rec.points3D))}


def _refine_lens(pc, rec):
    """A copy of rec with the lens free to change (one bundle adjustment)."""
    r2 = pc.Reconstruction(rec)
    ba = pc.BundleAdjustmentOptions()
    ba.refine_focal_length = True
    ba.refine_extra_params = True
    ba.refine_principal_point = False
    pc.bundle_adjustment(r2, ba)
    return r2


def _score(st):
    """v3: higher is better. Frames placed first; then the lens distortion
    the held lens needed (a wrong lens needs more), in steps of 0.03 so tiny
    differences do not count; then the error (a too short lens leaves more)."""
    if st is None:
        return (-1, 0, 0.0)
    return (st["frames"], -int(round(abs(st["k1"]) / 0.03)), -st["error_px"])


def main(job_path):
    import numpy as np
    import pycolmap as pc

    with open(job_path, "r", encoding="utf-8") as f:
        job = json.load(f)
    work = job["work_dir"]
    images = job["images_dir"]
    masks = job.get("masks_dir") or ""
    W, H = int(job["width"]), int(job["height"])
    focal = float(job.get("focal_px") or 0)
    mode = job.get("lens_mode") or ("auto" if job.get("refine_focal", True) else "held")
    if focal <= 0 and mode == "held":
        mode = "auto"  # a lens nobody gave cannot be held
    threads = int(job.get("num_threads") or 0)
    names_all = sorted(f for f in os.listdir(images) if not f.startswith("."))
    t0 = time.time()
    say("%s, pycolmap %s, %d images %dx%d, lens %s, mode %s"
        % (WORKER_VERSION, pc.__version__, len(names_all), W, H,
           ("%.1f px" % focal) if focal > 0 else "unknown", mode))

    db = os.path.join(work, "database.db")
    for p in (db, db + "-wal", db + "-shm"):
        if os.path.exists(p):
            os.remove(p)
    for d in os.listdir(work):
        if d.startswith("sparse"):
            shutil.rmtree(os.path.join(work, d), ignore_errors=True)

    # ------------------------------------------------------------ features
    start = focal if focal > 0 else 1.2 * max(W, H)  # COLMAP's own guess
    reader = pc.ImageReaderOptions()
    reader.camera_model = "SIMPLE_RADIAL"
    reader.camera_params = "%.6f,%.6f,%.6f,0" % (start, W / 2.0, H / 2.0)
    if masks:
        reader.mask_path = masks
    ext = pc.FeatureExtractionOptions()
    ext.max_image_size = max(W, H)
    ext.sift.max_num_features = int(job.get("max_features", 8192))
    if threads:
        ext.num_threads = threads
    say("finding features")
    pc.extract_features(db, images, camera_mode=pc.CameraMode.SINGLE,
                        reader_options=reader, extraction_options=ext)
    t1 = time.time()
    say("features done in %.0f s" % (t1 - t0))

    # ------------------------------------------------------------ matching
    pairing = pc.SequentialPairingOptions()
    pairing.overlap = int(job.get("overlap", 15))
    pairing.quadratic_overlap = True
    pairing.loop_detection = False
    say("matching neighbouring frames (overlap %d)" % pairing.overlap)
    pc.match_sequential(db, pairing_options=pairing)
    t2 = time.time()
    say("matching done in %.0f s" % (t2 - t1))

    # ------------------------------------------------------------ the lens
    rounds = []          # what each round found, for result.json
    ladder = []
    pieces = {}          # id(reconstruction) -> the pieces its round made
    if mode == "refined":
        _set_lens(db, start, W, H)
        say("solving the camera (lens free from the start)")
        rec, sizes = _map(pc, db, images, os.path.join(work, "sparse_1"), True, threads=threads)
        pieces[id(rec)] = sizes
        if rec is not None:
            rounds.append(dict(_stats(rec), round=1, how="refined from the start"))
        chosen = rec
        used = "refined from the start (v1 way)"
    else:
        first_secs = []                              # how long the first lens took

        def held(fpx, tag):
            """Every frame placed with the lens held at fpx. A lens far off
            is slow to place (a test: 10 minutes for one 3 minutes was
            enough for), so after the first lens each try gets at most twice
            the first one's time, and stops with what it placed by then."""
            _set_lens(db, fpx, W, H)
            cap = max(90.0, 2.0 * first_secs[0]) if first_secs else 0.0
            say("%s: placing every frame with the lens held at %.1f px (%.0f mm on a full frame)%s"
                % (tag, fpx, fpx * 36.0 / W, (", at most %.0f s" % cap) if cap else ""))
            t_ = time.time()
            r, sizes = _map(pc, db, images, os.path.join(work, "sparse_" + tag.replace(" ", "_")),
                            False, threads=threads, max_seconds=cap)
            if not first_secs and r is not None:
                first_secs.append(time.time() - t_)
            pieces[id(r)] = sizes
            st = _stats(r) if r is not None else None
            if st:
                say("%s: %d frames, k1 %.3f, error %.2f px" % (tag, st["frames"], st["k1"], st["error_px"]))
            else:
                say("%s: could not place the first frames" % tag)
            return r, st
        best = None                                  # (fpx, rec, stats, label)
        if focal > 0:
            r, st = held(focal, "given lens")
            rounds.append(dict(st or {"frames": 0, "focal_px": focal}, round=0, how="held as given"))
            best = (focal, r, st, "given")
            n_all = len(names_all)
            suspect = st is None or st["frames"] < 0.9 * n_all or abs(st["k1"]) > K1_SUSPECT
            if mode == "held":
                chosen, used = r, "held (refine_lens off)"
            elif suspect:
                say("the given lens looks wrong (%s): trying common lenses"
                    % ("few frames placed" if not st or st["frames"] < 0.9 * n_all
                       else "large lens distortion k1 %.3f" % st["k1"]))
        if mode != "held" and (focal <= 0 or suspect):
            # 1. v3: the LADDER, every frame each time (a sample of the
            # frames could not be placed at all on a test shot)
            tried = {}
            todo = list(LADDER_MM)
            while todo:
                mm = todo.pop(0)
                if mm in tried:
                    continue
                fpx = mm / 36.0 * W
                if focal > 0 and abs(fpx / focal - 1) < 0.08:
                    tried[mm] = None                 # the given lens, already done
                    continue
                r, st = held(fpx, "lens %.0f mm" % mm)
                tried[mm] = st
                ladder.append({"mm_full_frame": mm, "focal_px": fpx,
                               "frames": st["frames"] if st else 0, "of": len(names_all),
                               "k1": st["k1"] if st else None,
                               "error_px": st["error_px"] if st else None})
                if best is None or _score(st) > _score(best[2]):
                    best = (fpx, r, st, "%.0f mm" % mm)
                if not todo:
                    # the best at an end of the ladder: one step further out
                    for end, further in LADDER_ENDS.items():
                        if best[3] == "%.0f mm" % end and further not in tried:
                            todo.append(further)
            say("starting from %s (%.1f px)" % (best[3], best[0]))
        if mode != "held":
            # 2. fine-tune: let the lens change with everything placed, then
            # place every frame again with it (at most 3 rounds)
            f_now, rec, st, label = best
            chosen, used = rec, "held at %s" % label
            for rnd in range(1, 4):
                if rec is None or st is None:
                    break
                r2 = _refine_lens(pc, rec)
                pieces[id(r2)] = pieces.get(id(rec), [])
                s2 = dict(_stats(r2), round=rnd, how="lens refined")
                rounds.append(dict(st, round=rnd, how="held"))
                rounds.append(s2)
                ratio = s2["focal_px"] / max(1e-9, f_now)
                sane = 0.5 <= ratio <= 2.0 and abs(s2["k1"]) < 0.5
                worse = abs(s2["k1"]) > abs(st["k1"]) + 0.01
                say("round %d: held %.1f px k1 %.3f %.2f px; refined %.1f px k1 %.3f %.2f px"
                    % (rnd, f_now, st["k1"], st["error_px"], s2["focal_px"], s2["k1"], s2["error_px"]))
                if not sane or worse:
                    used += "; refining it further was %s" % (
                        "not sane (%+.0f%%)" % (100 * (ratio - 1)) if not sane
                        else "no better")
                    break
                if abs(ratio - 1) < 0.02:
                    chosen, used = r2, "%s, fine-tuned (%+.1f%%)" % (label, 100 * (s2["focal_px"] / best[0] - 1))
                    break
                # a bigger change: place every frame again with it, and only
                # keep it if that works at least as well
                r3, st3 = held(s2["focal_px"], "round %d" % (rnd + 1))
                if st3 is None or _score(st3) < _score(st):
                    used += "; a refined %.1f px placed the frames worse, so it was not kept" % s2["focal_px"]
                    break
                f_now, rec, st = s2["focal_px"], r3, st3
                chosen, used = r3, "%s, refined to %.1f px over %d round%s" % (
                    label, f_now, rnd, "" if rnd == 1 else "s")
    t3 = time.time()
    if chosen is None:
        raise RuntimeError("COLMAP could not start a model: too few matches "
                           "between the first frames")
    rec = chosen
    st = _stats(rec)
    say("solve done in %.0f s; lens %.1f px, k1 %.3f (%s)"
        % (t3 - t2, st["focal_px"], st["k1"], used))

    txt = os.path.join(work, "model_txt")
    shutil.rmtree(txt, ignore_errors=True)
    os.makedirs(txt, exist_ok=True)
    rec.write_text(txt)

    # ------------------------------------------------------------ export
    cams = {}
    for cid, cam in rec.cameras.items():
        cams[str(cid)] = {"model": cam.model_name, "width": int(cam.width),
                          "height": int(cam.height),
                          "params": [float(v) for v in cam.params],
                          "focal_px": float(cam.mean_focal_length())}
    frames = []
    for iid in rec.reg_image_ids():
        im = rec.image(iid)
        pose = im.cam_from_world
        if callable(pose):
            pose = pose()
        R = np.asarray(pose.rotation.matrix(), dtype=float)
        t = np.asarray(pose.translation, dtype=float).reshape(3)
        C = -R.T @ t
        frames.append({"name": im.name, "camera_id": int(im.camera_id),
                       "R_cam_from_world": R.tolist(),
                       "t_cam_from_world": t.tolist(),
                       "center": C.tolist(),
                       "num_points": int(im.num_points3D)})
    frames.sort(key=lambda f: f["name"])
    pts = []
    for pid, p3 in rec.points3D.items():
        pts.append([float(p3.xyz[0]), float(p3.xyz[1]), float(p3.xyz[2]),
                    int(p3.color[0]), int(p3.color[1]), int(p3.color[2]),
                    float(p3.error), int(p3.track.length())])
    last = [r for r in rounds if r.get("how") == "held"]
    out = {
        "worker": WORKER_VERSION, "pycolmap": pc.__version__,
        "convention": "COLMAP / OpenCV: camera x right, y down, z forward; "
                      "x_cam = R_cam_from_world * x_world + t; center = camera "
                      "position in world; world units are arbitrary (no scale)",
        "images_total": len(names_all),
        "images_registered": len(frames),
        "models": [{"id": int(k), "images": int(n)} for n, k in pieces.get(id(rec), [])]
                  or [{"id": 0, "images": len(frames)}],
        "mean_reprojection_error_px": float(rec.compute_mean_reprojection_error()),
        "num_points": len(pts),
        "cameras": cams, "frames": frames, "points": pts,
        "lens_choice": {"mode": mode, "given_px": focal, "used": used,
                        "rounds": rounds, "ladder": ladder,
                        "summary": "lens %s" % used},
        "seconds": {"features": round(t1 - t0, 1), "matching": round(t2 - t1, 1),
                    "solve": round(t3 - t2, 1)},
    }
    if mode != "refined" and last:
        out["held_rounds"] = len(last)
    with open(os.path.join(work, "result.json"), "w", encoding="utf-8") as f:
        json.dump(out, f)
    say("registered %d of %d images, %d points, mean reprojection error "
        "%.2f px" % (out["images_registered"], out["images_total"],
                     out["num_points"], out["mean_reprojection_error_px"]))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("usage: _colmap_worker.py job.json")
        sys.exit(2)
    try:
        main(sys.argv[1])
    except Exception as ex:
        import traceback
        traceback.print_exc()
        print("[colmap] FAILED: %s" % ex, flush=True)
        sys.exit(1)
