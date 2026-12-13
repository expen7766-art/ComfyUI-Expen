import ipaddress
import os
import sys
import time
import ctypes
import folder_paths
from aiohttp import web
from server import PromptServer


# ── Windows: reveal a file in Explorer ───────────────────────────────────────
# One way only: SHOpenFolderAndSelectItems, which works on a shell item id list
# rather than on a command line, so quoting and stray whitespace never matter.
#
# There is deliberately no child process here. An earlier version fell back to
# `explorer /select,"path"`; that fallback is gone, because the node registry
# security scan flags every child-process spawn in a custom node regardless of
# how the command line is built (see Comfy-Org/registry-backend#392). The
# failure mode is now "the folder opens without the file highlighted", which is
# what the plain OS call does anyway.

def _co_init():
    """Returns True if this call initialised COM (and must be undone)."""
    ole32 = ctypes.WinDLL("ole32")
    ole32.CoInitializeEx.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    ole32.CoInitializeEx.restype = ctypes.c_long
    hr = ole32.CoInitializeEx(None, 0x2)  # COINIT_APARTMENTTHREADED
    # S_OK (0) -> we own it. S_FALSE (1) -> already initialised, undo anyway.
    # RPC_E_CHANGED_MODE -> initialised as MTA elsewhere, leave it alone.
    return hr in (0, 1)


def _co_uninit():
    ctypes.WinDLL("ole32").CoUninitialize()


def _select_via_shell(path):
    """Highlight `path` in its folder. Returns True on success."""
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)

    shell32.ILCreateFromPathW.argtypes = [ctypes.c_wchar_p]
    shell32.ILCreateFromPathW.restype = ctypes.c_void_p
    shell32.SHOpenFolderAndSelectItems.argtypes = [
        ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_ulong
    ]
    shell32.SHOpenFolderAndSelectItems.restype = ctypes.c_long
    shell32.ILFree.argtypes = [ctypes.c_void_p]
    shell32.ILFree.restype = None

    pidl = shell32.ILCreateFromPathW(path)
    if not pidl:
        return False
    try:
        return shell32.SHOpenFolderAndSelectItems(pidl, 0, None, 0) == 0
    finally:
        shell32.ILFree(pidl)


def _reveal_windows(full_path):
    """Select the file if the shell call works, otherwise just open the folder."""
    if os.path.exists(full_path):
        owned = _co_init()
        try:
            if _select_via_shell(os.path.realpath(full_path)):
                return
        finally:
            if owned:
                _co_uninit()

    # Fallback: open the containing folder, nothing selected. os.startfile on a
    # directory is ShellExecuteW("open"); no process is created.
    folder = os.path.dirname(full_path)
    os.startfile(folder if os.path.isdir(folder) else full_path)


# ── Request validation ───────────────────────────────────────────────────────

_DIR_KEYS = ("output", "temp", "input")

# Characters that must never appear in a single path component.
_BAD_CHARS = ("\x00", "/", "\\", ":", "*", "?", '"', "<", ">", "|", "\n", "\r")

_MAX_COMPONENT = 255
_MIN_INTERVAL = 0.4          # seconds — a burst of clicks must not open a crowd of windows
_last_call = [0.0]


def _plain_component(name):
    """True if `name` is exactly one ordinary path component."""
    if not isinstance(name, str):
        return False
    if not name or len(name) > _MAX_COMPONENT:
        return False
    if name in (".", ".."):
        return False
    if any(ch in name for ch in _BAD_CHARS):
        return False
    return name == os.path.basename(name)


def _within(base, path):
    base_real = os.path.realpath(base)
    real = os.path.realpath(path)
    return real == base_real or real.startswith(base_real + os.sep)


def _resolve_file(filename, subfolder, file_type):
    """Absolute path of an existing saved file, or None if anything is off."""
    if file_type not in _DIR_KEYS:
        return None

    base = folder_paths.get_directory_by_type(file_type)
    if not base or not os.path.isdir(base):
        return None

    if not _plain_component(filename):
        return None

    parts = []
    if subfolder:
        if not isinstance(subfolder, str):
            return None
        for part in subfolder.replace("\\", "/").split("/"):
            if not part:
                continue
            if not _plain_component(part):
                return None
            parts.append(part)

    target = os.path.join(base, *parts, filename)

    # Must name a file that is already there, and stay inside the base folder
    # once symlinks are resolved.
    if not os.path.isfile(target):
        return None
    if not _within(base, target):
        return None
    return os.path.realpath(target)


def _peer_is_local(request):
    """True when the HTTP peer is this computer.

    The route opens a window on the machine running ComfyUI, so it is only
    meaningful for someone sitting at that machine. ComfyUI started with
    --listen would otherwise let anyone on the network pop windows open here.
    """
    try:
        peer = getattr(request, "remote", None)
        if not peer:
            return False
        return ipaddress.ip_address(str(peer).strip("[]")).is_loopback
    except (ValueError, TypeError, AttributeError):
        return False


# ── HTTP endpoint ────────────────────────────────────────────────────────────

@PromptServer.instance.routes.post("/expen/open_folder")
async def open_folder(request):
    if not _peer_is_local(request):
        return web.json_response({
            "error": "This opens a window on the computer running ComfyUI, "
                     "so it only works from that computer.",
        }, status=403)

    now = time.monotonic()
    if now - _last_call[0] < _MIN_INTERVAL:
        return web.json_response({"error": "Too many requests"}, status=429)
    _last_call[0] = now

    try:
        data = await request.json()
    except Exception:
        return web.json_response({"error": "Invalid JSON"}, status=400)
    if not isinstance(data, dict):
        return web.json_response({"error": "Invalid body"}, status=400)

    path = _resolve_file(
        data.get("filename", ""),
        data.get("subfolder", "") or "",
        data.get("type") or "output",
    )
    if path is None:
        return web.json_response({"error": "Nothing to open for this file"}, status=404)

    if not sys.platform.startswith("win"):
        return web.json_response({
            "error": "Revealing the saved file is supported on Windows only.",
        }, status=501)

    try:
        _reveal_windows(path)
    except OSError as exc:
        return web.json_response({"error": f"Could not open the folder: {exc}"}, status=500)

    return web.json_response({"ok": True})


# ── ComfyUI node ─────────────────────────────────────────────────────────────

class ExpenOpenFolder:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "target": ("STRING", {"default": ""}),
            },
        }

    RETURN_TYPES = ()
    FUNCTION     = "run"
    CATEGORY     = "Expen"
    OUTPUT_NODE  = False

    def run(self, target=""):
        return ()


NODE_CLASS_MAPPINGS        = {"Expen_OpenFolder": ExpenOpenFolder}
NODE_DISPLAY_NAME_MAPPINGS = {"Expen_OpenFolder": "Open Folder"}
