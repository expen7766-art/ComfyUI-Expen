"""Keeps the tile number handed to a tiler inside its valid range.

Both tilers use the same convention: 0 means "all tiles", and any other value
N selects the single tile N. Only values above the tile count are a problem —
they make the tiler fail (IndexError in Steudio, ValueError in Hildegard).

Why this has to happen server-side: Selected Tile can only bound its number by
the tile count of the *previous* run, because the new grid does not exist
until the prompt has executed. The first run after the grid shrinks therefore
still submits an out-of-range number. Here the real count is known.

The count comes from `dac_data` — both packs emit the same keys
(tile_width, tile_height, overlap_x, overlap_y, grid_x, grid_y, tile_order),
so grid_x * grid_y is the tile count for either tiler. Fallbacks cover a node
that receives the tiles themselves instead of dac_data.

The guard is silent by design: it changes nothing on the canvas and writes
nothing to the workflow, so nobody has to watch a number or keep it in sync.
A single line in the server log records what was adjusted.

If a pack is missing or changes its signature, nothing is patched and
behaviour is exactly as before. It never raises on its own.
"""

import inspect

# 0 is a sentinel meaning "all tiles" in both Steudio and Hildegard.
ALL_TILES = 0

MODULE_HINTS = ("ComfyUI_Steudio", "hildegard")
METHOD = "execute"
INDEX_ARG = "tile"


def _count_from_dac(dac):
    """grid_x * grid_y from a dac_data payload, or None.

    Accepts a dict, any mapping, or an object exposing the fields as
    attributes — the packs hand out a JSON-like dict today, but the guard
    should not depend on that staying true.
    """
    if dac is None:
        return None

    def field(name):
        try:
            return dac[name]
        except (KeyError, TypeError, IndexError):
            return getattr(dac, name, None)

    try:
        gx = int(field("grid_x"))
        gy = int(field("grid_y"))
    except (TypeError, ValueError):
        return None

    return gx * gy if gx > 0 and gy > 0 else None


def _tile_count(a):
    """How many tiles the node is about to work on, or None if unknown."""
    n = _count_from_dac(a.get("dac_data"))
    if n:
        return n

    # Some node signatures receive the tiles themselves rather than a count.
    for key in ("image_tiles", "tiles", "images"):
        v = a.get(key)
        if isinstance(v, (list, tuple)) and v:
            return len(v)

    return None


def _call_clamped(fn, args, kwargs):
    try:
        bound = inspect.signature(fn).bind(*args, **kwargs)
    except (TypeError, ValueError):
        return fn(*args, **kwargs)

    a = bound.arguments
    tile = a.get(INDEX_ARG)
    if not isinstance(tile, int) or isinstance(tile, bool):
        return fn(*args, **kwargs)
    if tile == ALL_TILES:
        return fn(*args, **kwargs)  # "all tiles" — never touched

    count = _tile_count(a)
    if count is None:
        return fn(*args, **kwargs)

    fixed = min(tile, count)
    if fixed == tile:
        return fn(*args, **kwargs)

    a[INDEX_ARG] = fixed
    print(f"[ComfyUI-Expen] tile {tile} is beyond the {count} tiles of this run, using {fixed}")
    return fn(*bound.args, **bound.kwargs)


def _resolve(cls):
    """Find the callable to wrap: (function, name on the class, is classmethod)."""
    # Old style: a plain method named execute.
    raw = cls.__dict__.get(METHOD)
    if isinstance(raw, classmethod):
        return raw.__func__, METHOD, True
    if callable(raw):
        return raw, METHOD, False

    # New style: the method named by FUNCTION, which may be a classmethod.
    fn_name = getattr(cls, "FUNCTION", None)
    if isinstance(fn_name, str):
        raw = cls.__dict__.get(fn_name)
        if isinstance(raw, classmethod):
            return raw.__func__, fn_name, True
        if callable(raw):
            return raw, fn_name, False

    return None, None, False


def _takes_tile_index(fn):
    """True only for the nodes that actually receive a tile number.

    Every class in a pack shares the pack name in its module path, so matching
    on the module alone would wrap planners, combiners and helpers too. They
    would never change behaviour — no `tile` argument to clamp — but they would
    each print a line at startup. Selecting on the signature keeps the log
    honest: one line per node that is genuinely guarded.
    """
    try:
        params = inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False
    return INDEX_ARG in params


def _wrap(cls):
    target, name, as_classmethod = _resolve(cls)
    if target is None or not callable(target):
        return False
    if getattr(target, "_expen_guarded", False):
        return False
    if not _takes_tile_index(target):
        return False

    def guarded(*a, **kw):
        return _call_clamped(target, a, kw)

    guarded._expen_guarded = True
    guarded.__name__ = getattr(target, "__name__", METHOD)

    if as_classmethod:
        setattr(cls, name, classmethod(guarded))
    else:
        setattr(cls, name, guarded)
    return True


def apply_guard():
    """Wrap the tiler nodes if they are loaded. Never raises."""
    try:
        import nodes
        mappings = getattr(nodes, "NODE_CLASS_MAPPINGS", None) or {}
    except Exception:
        return

    for cls in list(mappings.values()):
        try:
            modname = (getattr(cls, "__module__", "") or "").lower()
            if not any(h.lower() in modname for h in MODULE_HINTS):
                continue
            if _wrap(cls):
                print(f"[ComfyUI-Expen] tile range guard active for {cls.__name__}")
        except Exception:
            continue


# Node packs load in alphabetical order, so the tilers may not be registered
# yet when this module is imported. Server startup runs after every pack has
# loaded — that is the reliable point.
apply_guard()

try:
    from server import PromptServer

    async def _expen_startup(_app):
        apply_guard()

    PromptServer.instance.app.on_startup.append(_expen_startup)
except Exception as e:
    print(f"[ComfyUI-Expen] startup hook unavailable: {e}")
