import numpy as np
import torch
from PIL import Image, ImageColor, ImageDraw, ImageFont

_FONT_NAMES = ("arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf", "arial.ttf")


def _font(size):
    size = max(8, int(size))
    for name in _FONT_NAMES:
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            pass
    try:
        return ImageFont.load_default(size=size)
    except Exception:
        return ImageFont.load_default()


def _parse_color(value, default=(0, 255, 0)):
    try:
        return tuple(int(c) for c in ImageColor.getrgb(str(value).strip())[:3])
    except Exception:
        return default


def _first(v):
    return v[0] if isinstance(v, (list, tuple)) else v


def _draw_number(arr, number, size_percent, opacity, blend="Difference", border=0, color="#00FF00"):
    """arr: uint8 [H,W,3]. Draws the tile number and (optionally) a black border."""
    h, w, _ = arr.shape
    text = str(number)

    b_px = min(int(border), h // 2, w // 2)
    if opacity <= 0:
        # numbers disabled - only the border is applied, if requested
        if b_px > 0:
            arr[:b_px, :, :] = 0
            arr[-b_px:, :, :] = 0
            arr[:, :b_px, :] = 0
            arr[:, -b_px:, :] = 0
        return arr

    probe = Image.new("L", (8, 8))
    pd = ImageDraw.Draw(probe)
    ref = _font(200)
    b = pd.textbbox((0, 0), text, font=ref)
    ref_h = max(1, b[3] - b[1])

    # digit height = size_percent % of the tile's shorter side
    size = 200 * (min(w, h) * size_percent / 100.0) / ref_h
    font = _font(size)
    b = pd.textbbox((0, 0), text, font=font)
    tw, th = b[2] - b[0], b[3] - b[1]
    # shrink multi-digit numbers that would overflow the width
    if tw > w * 0.92:
        font = _font(size * (w * 0.92) / tw)
        b = pd.textbbox((0, 0), text, font=font)
        tw, th = b[2] - b[0], b[3] - b[1]

    mask_img = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(mask_img)
    pos = ((w - tw) / 2 - b[0], (h - th) / 2 - b[1])
    d.text(pos, text, font=font, fill=255)
    m = (np.asarray(mask_img, dtype=np.float32) / 255.0 * opacity)[..., None]

    a32 = arr.astype(np.float32)
    if blend == "Solid color":
        rgb = np.array(_parse_color(color), np.float32).reshape(1, 1, 3)
        out = a32 * (1 - m) + rgb * m
    elif blend == "Difference":
        # same as Photoshop: a white layer in Difference mode inverts the pixels under the digits
        out = a32 * (1 - m) + (255.0 - a32) * m
    else:
        mean = a32.reshape(-1, 3).mean(axis=0)
        inv = 255.0 - mean
        inv_lum = 0.299 * inv[0] + 0.587 * inv[1] + 0.114 * inv[2]
        if 90 < inv_lum < 165:  # inverted mid-grey is barely visible: fall back to black/white
            mean_lum = 0.299 * mean[0] + 0.587 * mean[1] + 0.114 * mean[2]
            inv = np.zeros(3, np.float32) if mean_lum >= 128 else np.full(3, 255.0, np.float32)
        out = a32 * (1 - m) + inv.reshape(1, 1, 3) * m

    out = np.clip(out, 0, 255).astype(np.uint8)

    if b_px > 0:  # black border inset along the tile edge
        out[:b_px, :, :] = 0
        out[-b_px:, :, :] = 0
        out[:, :b_px, :] = 0
        out[:, -b_px:, :] = 0
    return out


class ExpenTileNumbers:
    INPUT_IS_LIST = True

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "tiles": ("IMAGE",),
                "size_percent": ("INT", {"default": 70, "min": 10, "max": 100}),
                "opacity": ("FLOAT", {"default": 0.5, "min": 0.0, "max": 1.0, "step": 0.05}),
                "start_number": ("INT", {"default": 1, "min": 0, "max": 9999}),
            },
            "optional": {
                "blend": (["Difference", "Inverted tile color", "Solid color"], {"default": "Difference"}),
                "border_px": ("INT", {"default": 4, "min": 0, "max": 64}),
                "color": ("STRING", {"default": "#00FF00"}),
            },
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("tiles",)
    FUNCTION = "run"
    CATEGORY = "Expen"

    def run(self, tiles, size_percent, opacity, start_number,
            blend="Difference", border_px=4, color="#00FF00"):
        size_percent = int(_first(size_percent))
        opacity = float(_first(opacity))
        start = int(_first(start_number))
        blend = _first(blend)
        border_px = int(_first(border_px))
        color = _first(color)

        batch = torch.cat([t if t.dim() == 4 else t.unsqueeze(0) for t in tiles], dim=0)

        # opacity=0 and no border - nothing to draw: return tiles untouched,
        # without converting to uint8 (no precision loss, no wasted time)
        if opacity <= 0.0 and border_px <= 0:
            return (batch,)

        out = []
        for i in range(batch.shape[0]):
            arr = (batch[i].detach().clamp(0, 1) * 255.0).round().to(torch.uint8).cpu().numpy()
            arr = _draw_number(arr, start + i, size_percent, opacity, blend, border_px, color)
            out.append(torch.from_numpy(arr.astype(np.float32) / 255.0))
        return (torch.stack(out, dim=0),)


NODE_CLASS_MAPPINGS = {"Expen_TileNumbers": ExpenTileNumbers}
NODE_DISPLAY_NAME_MAPPINGS = {"Expen_TileNumbers": "Tile Numbers"}