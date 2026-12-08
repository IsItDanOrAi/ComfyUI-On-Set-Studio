r"""
onset_ck_colour.py (ck-colour-v3): colour and frame plumbing for the
CorridorKey keyer, the COLMAP camera solve and the Actor Card bake. A helper:
it registers no nodes; onset_corridorkey.py, onset_colmap.py and
onset_actorcard.py import it.

v3 (2026-11-27): comments only.
v2 (2026-11-27): first shipped in On-Set Studio. The maths is unchanged. New: missing_tools()
and stop_if(), so a node with no ffmpeg on PATH says so in plain words
instead of Windows' "[WinError 2] The system cannot find the file
specified" from its first subprocess call.

Needs only what ComfyUI already has (numpy) plus ffmpeg and ffprobe on PATH.
No pip installs.

WHY THIS EXISTS
CorridorKey 2.0 does not convert camera log. It reads video as plain
sRGB / Rec.709, and through OpenCV it reads ProRes at 8 bits. A Sony FX3
S-Log3 clip fed straight in would be keyed as if its flat log picture were
the real picture, and the edge colour unmixing (hair, motion blur) assumes
linear light. So log footage is converted here first:

    ffmpeg decodes the clip's own Y'CbCr codes at 16 bits (no range change,
    nothing clipped)
      -> R'G'B' log codes (BT.709 or BT.2020 matrix, from the file)
      -> S-Log3 curve undone (Sony's published formula)
      -> S-Gamut3.Cine (or S-Gamut3) primaries to Rec.709 primaries
      -> scene-linear Rec.709, written as half-float EXR frames
    and CorridorKey runs in its linear mode (--frame_dir_linear).

Values above 1.0 (highlights) and slightly below 0 (out-of-gamut colour) are
kept in the EXR; nothing is clipped on the way in.
"""

import json
import math
import os
import re
import subprocess
import sys

import numpy as np

COLOUR_VERSION = "ck-colour-v3"

# --------------------------------------------------------------------- gamut
# CIE xy chromaticities. S-Gamut3 and S-Gamut3.Cine from Sony's technical
# summary for S-Gamut3.Cine/S-Log3 and S-Gamut3/S-Log3; Rec.709 from
# ITU-R BT.709. All share the D65 white point.
D65 = (0.3127, 0.3290)
PRIMARIES = {
    "rec709": ((0.640, 0.330), (0.300, 0.600), (0.150, 0.060)),
    "sgamut3cine": ((0.766, 0.275), (0.225, 0.800), (0.089, -0.087)),
    "sgamut3": ((0.730, 0.280), (0.140, 0.855), (0.100, -0.050)),
}


def rgb_to_xyz(prims, white=D65):
    """3x3 matrix from linear RGB with these primaries to CIE XYZ."""
    cols = []
    for x, y in prims:
        cols.append([x / y, 1.0, (1.0 - x - y) / y])
    P = np.array(cols, dtype=np.float64).T
    wx, wy = white
    W = np.array([wx / wy, 1.0, (1.0 - wx - wy) / wy])
    S = np.linalg.solve(P, W)
    return P * S


def gamut_matrix(src, dst="rec709"):
    """Linear src RGB -> linear dst RGB (same white, no adaptation)."""
    return np.linalg.solve(rgb_to_xyz(PRIMARIES[dst]), rgb_to_xyz(PRIMARIES[src]))


# ------------------------------------------------------------------- S-Log3
SLOG3_CUT = 171.2102946929 / 1023.0


def slog3_to_linear(v):
    """Sony S-Log3 decode. v = code value / 1023 (10-bit code scale, as
    recorded: 18% grey sits at code 420). Returns scene-linear reflection,
    0.18 = 18% grey."""
    v = np.asarray(v, dtype=np.float32)
    hi = (np.power(10.0, (v * 1023.0 - 420.0) / 261.5) * (0.18 + 0.01) - 0.01)
    lo = (v * 1023.0 - 95.0) * 0.01125000 / (171.2102946929 - 95.0)
    return np.where(v >= SLOG3_CUT, hi, lo).astype(np.float32)


# Y'CbCr -> R'G'B' luma coefficients by matrix
KR_KB = {"bt709": (0.2126, 0.0722), "bt2020nc": (0.2627, 0.0593),
         "bt2020c": (0.2627, 0.0593), "bt470bg": (0.299, 0.114),
         "smpte170m": (0.299, 0.114)}


def ycbcr16_to_codes(y, cb, cr, matrix="bt709"):
    """16-bit planes (ffmpeg yuv444p16le, the clip's own codes scaled up)
    -> R'G'B' as code / 1023 on the 10-bit scale, legal range kept as
    recorded (code 64 = 64/1023). Nothing clipped."""
    kr, kb = KR_KB.get(matrix, KR_KB["bt709"])
    kg = 1.0 - kr - kb
    yn = (y.astype(np.float32) / 64.0 - 64.0) / 876.0
    pb = (cb.astype(np.float32) / 64.0 - 512.0) / 896.0
    pr = (cr.astype(np.float32) / 64.0 - 512.0) / 896.0
    r = yn + 2.0 * (1.0 - kr) * pr
    b = yn + 2.0 * (1.0 - kb) * pb
    g = (yn - kr * r - kb * b) / kg
    rgb = np.stack([r, g, b], axis=-1)
    return (64.0 + rgb * 876.0) / 1023.0


# ------------------------------------------------------------------ display
def linear_to_display(lin, knee=0.8):
    """Scene-linear Rec.709 -> display sRGB 0..1 for previews and SAM3.
    A soft shoulder above `knee` keeps highlights from clipping hard;
    below it the picture is a plain sRGB encode (18% grey -> 0.46)."""
    x = np.maximum(np.asarray(lin, dtype=np.float32), 0.0)
    over = x > knee
    if np.any(over):
        room = 1.0 - knee
        x = np.where(over, knee + room * (1.0 - np.exp(-(x - knee) / room)), x)
    a = 0.055
    out = np.where(x <= 0.0031308, 12.92 * x, (1 + a) * np.power(x, 1 / 2.4) - a)
    return np.clip(out, 0.0, 1.0).astype(np.float32)


# ------------------------------------------------------------------- ffmpeg
def _exe(name):
    return name + (".exe" if os.name == "nt" else "")


def missing_tools(*names):
    """v2: the outside programs in `names` (ffmpeg, ffprobe) that are not on
    PATH, as lines for stop_if()."""
    import shutil
    out = []
    for n in names:
        if shutil.which(_exe(n)) is None and shutil.which(n) is None:
            out.append("%s is not on PATH. %s (ffmpeg.org). After installing, "
                       "`%s -version` must work in a new terminal; then "
                       "restart ComfyUI."
                       % (n, "Install ffmpeg" if n == "ffmpeg" else
                          "It comes with ffmpeg", n))
    return out


def stop_if(problems, node):
    """v2: one message listing everything missing, instead of stopping on the
    first. `node` is the node's display name."""
    if problems:
        raise RuntimeError(
            "%s cannot run yet:\n  - %s\nThese are optional tools; see "
            "'Optional: footage tools' in On-Set Studio's README."
            % (node, "\n  - ".join(problems)))


def _no_window():
    return 0x08000000 if os.name == "nt" else 0     # CREATE_NO_WINDOW


def probe(path, count=False):
    """Facts about the first video stream, from ffprobe. count=True reads
    the whole file to count its frames exactly (files without a frame
    count in their header need it); otherwise the header's count is used."""
    cmd = [_exe("ffprobe"), "-v", "error", "-select_streams", "v:0"]
    if count:
        cmd += ["-count_packets"]
    cmd += ["-show_entries",
           "stream=width,height,r_frame_rate,avg_frame_rate,nb_frames,"
           "nb_read_packets,pix_fmt,codec_name,color_space,color_transfer,"
           "color_primaries,color_range",
           "-of", "json", path]
    out = subprocess.run(cmd, capture_output=True, text=True,
                         creationflags=_no_window())
    if out.returncode != 0:
        raise RuntimeError("ffprobe could not read %s: %s"
                           % (path, (out.stderr or "").strip()[:300]))
    s = (json.loads(out.stdout).get("streams") or [None])[0]
    if not s:
        raise RuntimeError("no video stream in %s" % path)

    def rate(txt):
        try:
            a, b = txt.split("/")
            return float(a) / float(b) if float(b) else 0.0
        except Exception:
            return 0.0

    fps = rate(s.get("r_frame_rate", "")) or rate(s.get("avg_frame_rate", ""))
    frames = 0
    for k in ("nb_read_packets", "nb_frames"):
        try:
            frames = int(s.get(k) or 0)
        except ValueError:
            frames = 0
        if frames:
            break
    return {
        "width": int(s["width"]), "height": int(s["height"]),
        "fps": fps, "fps_text": s.get("r_frame_rate", ""),
        "frames": frames, "pix_fmt": s.get("pix_fmt", ""),
        "codec": s.get("codec_name", ""),
        "matrix": s.get("color_space") or "bt709",
        "transfer": s.get("color_transfer") or "",
        "primaries": s.get("color_primaries") or "",
        "range": s.get("color_range") or "",
    }


class YuvReader:
    """Reads a clip frame by frame as its own Y'CbCr codes at 16 bits
    (yuv444p16le): no range expansion, no clipping, no colour change."""

    def __init__(self, path, width, height, max_frames=0):
        self.w, self.h = width, height
        cmd = [_exe("ffmpeg"), "-v", "error", "-i", path, "-map", "0:v:0"]
        if max_frames:
            cmd += ["-frames:v", str(int(max_frames))]
        cmd += ["-pix_fmt", "yuv444p16le", "-f", "rawvideo", "-"]
        self.size = width * height * 3 * 2
        self.p = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE,
                                  creationflags=_no_window())

    def read(self):
        buf = _read_exact(self.p.stdout, self.size)
        if buf is None:
            return None
        a = np.frombuffer(buf, dtype="<u2").reshape(3, self.h, self.w)
        return a[0], a[1], a[2]

    def close(self):
        _close(self.p)


class ExrWriter:
    """Writes float RGB frames as a numbered half-float EXR sequence
    (ZIP16), through ffmpeg's own EXR encoder."""

    def __init__(self, folder, width, height, fps, start=0):
        os.makedirs(folder, exist_ok=True)
        self.w, self.h = width, height
        self.pattern = os.path.join(folder, "frame_%06d.exr")
        cmd = [_exe("ffmpeg"), "-v", "error", "-y", "-f", "rawvideo",
               "-pix_fmt", "gbrpf32le", "-s", "%dx%d" % (width, height),
               "-r", "%.6f" % (fps or 24.0), "-i", "-",
               "-c:v", "exr", "-format", "half", "-compression", "zip16",
               "-start_number", str(start), self.pattern]
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                                  stderr=subprocess.PIPE,
                                  creationflags=_no_window())

    def write(self, rgb):
        """rgb float32 [H, W, 3], scene-linear."""
        planes = np.stack([rgb[..., 1], rgb[..., 2], rgb[..., 0]])  # G B R
        self.p.stdin.write(np.ascontiguousarray(planes, dtype="<f4").tobytes())

    def close(self):
        try:
            self.p.stdin.close()
        except Exception:
            pass
        err = self.p.stderr.read().decode("utf-8", "replace") if self.p.stderr else ""
        code = self.p.wait()
        if code != 0:
            raise RuntimeError("ffmpeg EXR writer failed: %s" % err.strip()[:300])


def _read_exact(stream, n):
    chunks, got = [], 0
    while got < n:
        b = stream.read(n - got)
        if not b:
            return None
        chunks.append(b)
        got += len(b)
    return b"".join(chunks)


def _close(p):
    try:
        if p.stdout:
            p.stdout.close()
    except Exception:
        pass
    try:
        p.kill()
    except Exception:
        pass
    try:
        p.wait(timeout=5)
    except Exception:
        pass


class LogConverter:
    """S-Log3 Y'CbCr codes -> scene-linear Rec.709."""

    def __init__(self, gamut="sgamut3cine", matrix="bt709"):
        self.M = gamut_matrix(gamut).astype(np.float32)
        self.matrix = matrix

    def __call__(self, y, cb, cr):
        codes = ycbcr16_to_codes(y, cb, cr, self.matrix)
        lin = slog3_to_linear(codes)
        return lin @ self.M.T


def read_rgb_frames(source, start=0, count=0, step=1, rgba=False):
    """Yield float32 frames [H, W, 3 or 4] from a video file or a numbered
    image sequence (EXR or PNG), decoded by ffmpeg. EXR comes back as stored
    (scene-linear); video and PNG as 0..1 display values."""
    if os.path.isdir(source):
        files = sorted(f for f in os.listdir(source)
                       if f.lower().endswith((".exr", ".png")))
        if not files:
            raise RuntimeError("no EXR or PNG frames in %s" % source)
        m = re.match(r"^(.*?)(\d+)(\.\w+)$", files[0])
        if not m:
            raise RuntimeError("cannot read the numbering of %s" % files[0])
        prefix, digits, ext = m.group(1), m.group(2), m.group(3)
        first = int(digits)
        pattern = os.path.join(source, "%s%%0%dd%s" % (prefix, len(digits), ext))
        info_path = os.path.join(source, files[0])
        inputs = ["-start_number", str(first + start), "-i", pattern]
        total = len(files) - start
    else:
        info_path = source
        inputs = ["-i", source]
        total = 0
    pr = probe(info_path)
    w, h = pr["width"], pr["height"]
    chans = 4 if rgba else 3
    fmt = ("gbrapf32le" if rgba else "gbrpf32le")
    vf = []
    if not os.path.isdir(source) and start:
        vf.append("select=gte(n\\,%d)" % start)
    if step > 1:
        vf.append("select=not(mod(n\\,%d))" % step)
    cmd = [_exe("ffmpeg"), "-v", "error"] + inputs + ["-map", "0:v:0"]
    if vf:
        cmd += ["-vf", ",".join(vf), "-fps_mode", "passthrough"]
    if count:
        cmd += ["-frames:v", str(int(count))]
    cmd += ["-pix_fmt", fmt, "-f", "rawvideo", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         creationflags=_no_window())
    size = w * h * chans * 4
    try:
        while True:
            buf = _read_exact(p.stdout, size)
            if buf is None:
                break
            a = np.frombuffer(buf, dtype="<f4").reshape(chans, h, w)
            if rgba:
                yield np.stack([a[2], a[0], a[1], a[3]], axis=-1)
            else:
                yield np.stack([a[2], a[0], a[1]], axis=-1)
    finally:
        _close(p)
