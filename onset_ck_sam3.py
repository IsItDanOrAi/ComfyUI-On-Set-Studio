r"""
onset_ck_sam3.py (ck-sam3-v3): the first-frame hint for the CorridorKey
keyer, made by SAM3 through ComfyUI-RMBG's SAM3 Segmentation node. A helper:
it registers no nodes; onset_corridorkey.py imports it.

v3 (2026-11-27): comments only.
v2 (2026-11-27): first shipped in On-Set Studio. ComfyUI-RMBG is
optional: without it the keyer still runs with hint "none" or a wired
hint_mask.

The calling code was tested against a January 2026 ComfyUI-RMBG install,
with the prompt made a setting:
  - the node is found through ComfyUI's NODE_CLASS_MAPPINGS;
  - it is called the way ComfyUI calls it: every input it declares at its
    own default, ours put in by name (never by position, whose order
    changed between RMBG versions), model_name only when the node has one;
  - the MASK output is found by its type, not its position;
  - the model is dropped and its VRAM given back as soon as the hint is
    made, before CorridorKey starts.

A hint is a black and white picture of the first frame: white = the
subject to keep, black = everything else. Several phrases ("person, gun")
are each found on their own and joined, so a held prop counts as subject.
"""

import inspect

SAM3_HELPER_VERSION = "ck-sam3-v3"

SAM3_NODE = "SAM3Segment"
SAM3_MODELS = ("sam3.1_multiplex_fp16", "sam3")
CONFIDENCE = 0.5


class Sam3Hint:
    def __init__(self):
        self._node = None
        self.model = None

    def _find(self):
        import nodes
        cls = nodes.NODE_CLASS_MAPPINGS.get(SAM3_NODE)
        if cls is None:
            raise RuntimeError("ComfyUI-RMBG's SAM3 Segmentation node is not "
                               "loaded, so no hint can be made. Set hint to "
                               "'none' or wire a hint_mask.")
        return cls

    @staticmethod
    def _model_name(cls):
        try:
            spec = cls.INPUT_TYPES()
        except Exception:
            return None
        d = (spec.get("required") or {}).get("model_name") or \
            (spec.get("optional") or {}).get("model_name")
        if not d or not isinstance(d[0], (list, tuple)) or not d[0]:
            return None
        opts = list(d[0])
        for m in SAM3_MODELS:
            if m in opts:
                return m
        return opts[0]

    def _defaults(self):
        try:
            spec = type(self._node).INPUT_TYPES()
        except Exception:
            return {}
        out = {}
        for sect in ("required", "optional"):
            for name, d in (spec.get(sect) or {}).items():
                if not isinstance(d, (list, tuple)) or not d:
                    continue
                opts = d[1] if len(d) > 1 and isinstance(d[1], dict) else {}
                if "default" in opts:
                    out[name] = opts["default"]
                elif isinstance(d[0], (list, tuple)) and d[0]:
                    out[name] = d[0][0]
        return out

    def _func(self):
        return getattr(self._node, getattr(type(self._node), "FUNCTION",
                                           "segment"))

    def _mask_index(self):
        rt = list(getattr(type(self._node), "RETURN_TYPES", ()) or ())
        return rt.index("MASK") if "MASK" in rt else 1

    def _kwargs(self, image, prompt):
        want = self._defaults()
        want.update({"image": image, "prompt": prompt, "device": "Auto",
                     "confidence_threshold": CONFIDENCE,
                     "output_mode": "Merged", "unload_model": False,
                     "invert_output": False, "background": "Alpha",
                     "mask_blur": 0, "mask_offset": 0, "max_segments": 0,
                     "segment_pick": 0})
        if self.model:
            want["model_name"] = self.model
        try:
            sig = inspect.signature(self._func())
            names = [n for n, p in sig.parameters.items()
                     if p.kind in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY)]
            anykw = any(p.kind == p.VAR_KEYWORD for p in sig.parameters.values())
        except (TypeError, ValueError):
            return want
        if anykw:
            return want
        missing = [k for k in ("image", "prompt") if k not in names]
        if missing:
            raise RuntimeError("this RMBG's SAM3 segment() has no %s (it takes: "
                               "%s)" % (", ".join(missing), ", ".join(names)))
        return {k: v for k, v in want.items() if k in names}

    def mask(self, image, phrases):
        """image: torch float [1, H, W, 3], display values 0..1.
        phrases: list of prompts. Returns (bool numpy [H, W], notes)."""
        import numpy as np
        if self._node is None:
            cls = self._find()
            self.model = self._model_name(cls)
            self._node = cls()
        h, w = int(image.shape[1]), int(image.shape[2])
        total = np.zeros((h, w), dtype=bool)
        notes = []
        for ph in phrases:
            res = self._func()(**self._kwargs(image[:1, :, :, :3].float().cpu(), ph))
            if isinstance(res, dict):
                res = res.get("result", res)
            m = res[self._mask_index()]
            if m.dim() == 3:
                m = m[0]
            m = (m.float().cpu().numpy() > 0.5)
            if m.shape != (h, w):
                raise RuntimeError("SAM3 mask size %s differs from the frame %s"
                                   % (m.shape, (h, w)))
            notes.append("'%s' covers %.1f%% of the frame" % (ph, 100.0 * m.mean()))
            total |= m
        return total, notes

    def close(self):
        node, self._node = self._node, None
        if node is not None:
            try:
                getattr(node, "processor_cache", {}).clear()
            except Exception:
                pass
            del node
        try:
            import gc
            gc.collect()
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass
