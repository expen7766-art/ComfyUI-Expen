import math

import torch
import torch.nn.functional as F

MODES = ["Low frequency", "Global (whole tile)"]


def _first(v):
    return v[0] if isinstance(v, (list, tuple)) else v


def _flatten(items):
    out = []
    for t in items:
        if t.dim() == 3:
            t = t.unsqueeze(0)
        for i in range(t.shape[0]):
            out.append(t[i:i + 1])
    return out


def _luma(x):  # [1,H,W,3] -> [1,1,H,W]
    y = 0.299 * x[..., 0] + 0.587 * x[..., 1] + 0.114 * x[..., 2]
    return y.unsqueeze(1)


def _gauss_blur(t, sigma):
    if sigma < 0.5:
        return t
    r = int(math.ceil(3 * sigma))
    xs = torch.arange(-r, r + 1, dtype=t.dtype, device=t.device)
    k = torch.exp(-(xs ** 2) / (2 * sigma ** 2))
    k = k / k.sum()
    c = t.shape[1]
    kx = k.view(1, 1, 1, -1).repeat(c, 1, 1, 1)
    ky = k.view(1, 1, -1, 1).repeat(c, 1, 1, 1)
    t = F.pad(t, (r, r, 0, 0), mode="replicate")
    t = F.conv2d(t, kx, groups=c)
    t = F.pad(t, (0, 0, r, r), mode="replicate")
    return F.conv2d(t, ky, groups=c)


def _delta(y_out, y_ref, mode, radius_pct):
    """Brightness correction: [1,1,H,W] (or a scalar in Global mode)."""
    if mode == "Global (whole tile)":
        return y_ref.mean() - y_out.mean()

    h, w = y_out.shape[-2:]
    s = max(1, min(h, w) // 128)  # computed on a downscaled copy: much faster
    if s > 1:
        size = (max(1, h // s), max(1, w // s))
        a = F.interpolate(y_out, size=size, mode="area")
        b = F.interpolate(y_ref, size=size, mode="area")
    else:
        a, b = y_out, y_ref
    d = _gauss_blur(b - a, (radius_pct / 100.0) * min(h, w) / s)
    return F.interpolate(d, size=(h, w), mode="bilinear", align_corners=False)


class ExpenTileBrightnessMatch:
    INPUT_IS_LIST = True
    OUTPUT_IS_LIST = (True,)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "images": ("IMAGE",),
                "reference": ("IMAGE",),
                "mode": (MODES, {"default": "Low frequency"}),
                "strength": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 1.0, "step": 0.05}),
                "radius_percent": ("INT", {"default": 15, "min": 2, "max": 50}),
            }
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("images",)
    FUNCTION = "run"
    CATEGORY = "Expen"

    def run(self, images, reference, mode, strength, radius_percent):
        mode = _first(mode)
        strength = float(_first(strength))
        radius_pct = float(_first(radius_percent))

        tiles = _flatten(images)
        refs = _flatten(reference)
        if len(refs) == 1 and len(tiles) > 1:
            refs = refs * len(tiles)
        if len(refs) != len(tiles):
            raise ValueError(
                f"Tile Brightness Match: tiles={len(tiles)}, reference={len(refs)} - "
                "tile and reference counts must match"
            )

        out = []
        for x, r in zip(tiles, refs):
            x = x.float()
            r = r.float()
            if r.shape[1:3] != x.shape[1:3]:
                r = F.interpolate(r.permute(0, 3, 1, 2), size=x.shape[1:3],
                                  mode="bilinear", align_corners=False).permute(0, 2, 3, 1)
            d = _delta(_luma(x), _luma(r), mode, radius_pct)
            if d.dim() == 4:
                d = d.permute(0, 2, 3, 1)  # [1,H,W,1]
            out.append((x + strength * d).clamp(0, 1))
        return (out,)


NODE_CLASS_MAPPINGS = {"Expen_TileBrightnessMatch": ExpenTileBrightnessMatch}
NODE_DISPLAY_NAME_MAPPINGS = {"Expen_TileBrightnessMatch": "Tile Brightness Match"}