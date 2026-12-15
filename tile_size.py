# Tile grid math (function _plan and the TILERS / OVERLAPS tables) is adapted from
# ComfyUI_Steudio by Steudio (https://github.com/Steudio/ComfyUI_Steudio),
# licensed GPL-3.0. The tiler sizes 16 (Hildegard) and 8 (Steudio) follow the
# Hildegard-Refiner pack by 42lux (https://github.com/42lux/ComfyUI-42lux-Hildegard-Refiner),
# which builds on the same grid solver. See NOTICE.md.
# This file is part of ComfyUI-Expen, licensed under GPL-3.0 (see LICENSE).
import math
from fractions import Fraction

OVERLAPS = {
    "None": Fraction(0),
    "1/64 Tile": Fraction(1, 64),
    "1/32 Tile": Fraction(1, 32),
    "1/16 Tile": Fraction(1, 16),
    "1/8 Tile": Fraction(1, 8),
    "1/4 Tile": Fraction(1, 4),
    "1/2 Tile": Fraction(1, 2),
}

TILERS = {"Hildegard": 16, "Steudio": 8}
SHAPES = ["Match image ratio", "Square 1:1"]


def _plan(w, h, tw, th, f):
    """Exact port of the Hildegard Plan / Steudio calculation (min_scale_factor = 1.0)."""
    ox = int(f * tw)
    oy = int(f * th)
    if w <= h:
        mf = math.ceil(w / tw)
        while True:
            uw = tw * mf
            gx = math.ceil(uw / tw)
            uw = tw * gx - ox * (gx - 1)
            r = uw / w
            if r >= 1.0:
                break
            mf += 1
        uh = int(h * r)
        gy = math.ceil((uh - oy) / (th - oy))
        if gy > 1:
            oy = round((th * gy - uh) / (gy - 1))
    else:
        mf = math.ceil(h / th)
        while True:
            uh = th * mf
            gy = math.ceil(uh / th)
            uh = th * gy - oy * (gy - 1)
            r = uh / h
            if r >= 1.0:
                break
            mf += 1
        uw = int(w * r)
        gx = math.ceil((uw - ox) / (tw - ox))
        if gx > 1:
            ox = round((tw * gx - uw) / (gx - 1))
    return uw, uh, gx, gy


class ExpenTileSize:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "tiles_per_side": ("INT", {"default": 2, "min": 1, "max": 64}),
                "overlap": (list(OVERLAPS.keys()), {"default": "1/16 Tile"}),
            },
            "optional": {
                "model_scale": ("INT", {"default": 1, "min": 1, "max": 4}),
                "tiler": (list(TILERS.keys()), {"default": "Hildegard"}),
                "tile_shape": (SHAPES, {"default": "Match image ratio"}),
            },
        }

    RETURN_TYPES = ("INT", "INT", "STRING", "INT", "INT")
    RETURN_NAMES = ("tile_width", "tile_height", "info",
                    "final_width", "final_height")
    FUNCTION = "run"
    CATEGORY = "Expen"

    def run(self, image, tiles_per_side, overlap,
            model_scale=1, tiler="Hildegard",
            tile_shape="Match image ratio"):
        w = int(image.shape[2])
        h = int(image.shape[1])
        n = int(tiles_per_side)
        f = OVERLAPS[overlap]
        scale = max(1, min(4, int(model_scale)))
        q = TILERS.get(tiler, 16)
        short = min(w, h)

        # tile size along the short side (rounded up to a multiple of q)
        s = math.ceil(Fraction(short) / (n - (n - 1) * f) / q) * q

        if tile_shape == "Square 1:1":
            tw = th = s
        else:
            # long side derived from the image aspect ratio
            tw = math.ceil(Fraction(s * w, short) / q) * q
            th = math.ceil(Fraction(s * h, short) / q) * q

        # exact reproduction of what the tiler will do
        uw, uh, gx, gy = _plan(w, h, tw, th, float(f))

        fw = uw * scale
        fh = uh * scale
        mp = f"{tw * th / 1_000_000:.2f}".replace(".", ",")
        ov_label = overlap.replace(" Tile", "")

        text = (
            f"Input Resolution {w}x{h}\n"
            f"Tile Resolution {tw}x{th} = {mp} MPs\n"
            f"Grid = {gx} x {gy} = {gx * gy} Tiles\n"
            f"Overlap {ov_label}\n"
            f"Final Resolution {fw}x{fh}"
        )
        return (tw, th, text, fw, fh)

NODE_CLASS_MAPPINGS = {"Expen_TileSize": ExpenTileSize}
NODE_DISPLAY_NAME_MAPPINGS = {"Expen_TileSize": "Tile Size Optimization"}