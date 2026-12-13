import os
import sys
import ctypes
import subprocess
import folder_paths
from aiohttp import web
from server import PromptServer


# ── Windows: reveal a file in Explorer ────────────────────────────────────────
# Two ways, in order of reliability:
#
# 1. SHOpenFolderAndSelectItems — works on a shell item id list, not on a
#    command line, so quoting and stray whitespace never matter.
# 2. explorer /select,"path" — passed as one raw string with the quotes around
#    the path only. The list form subprocess.Popen(["explorer", "/select,..."])
#    is NOT usable: Python quotes the whole argument including the switch and
#    Explorer then ignores /select and opens the default folder.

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


def _reveal_windows(full_path, real_base):
    if os.path.exists(full_path):
        owned = _co_init()
        try:
            if _select_via_shell(full_path):
                return
        finally:
            if owned:
                _co_uninit()

        # Fallback: the raw command line, quotes around the path alone.
        # shell=False, so cmd.exe is never involved.
        if '"' not in full_path:
            try:
                subprocess.Popen(f'explorer /select,"{full_path}"')
                return
            except OSError:
                pass

    folder = os.path.dirname(full_path)
    target = folder if os.path.isdir(folder) else real_base
    os.startfile(target)


# ── HTTP endpoint ─────────────────────────────────────────────────────────────

@PromptServer.instance.routes.post("/expen/open_folder")
async def open_folder(request):
    try:
        data = await request.json()
    except Exception:
        return web.json_response({"error": "Invalid JSON"}, status=400)

    filename  = data.get("filename", "")
    subfolder = data.get("subfolder", "")
    file_type = data.get("type", "output")

    if not filename:
        return web.json_response({"error": "filename is required"}, status=400)

    base_dir = folder_paths.get_directory_by_type(file_type)
    if base_dir is None:
        return web.json_response({"error": f"Unknown type: {file_type}"}, status=400)

    full_path = os.path.normpath(os.path.join(base_dir, subfolder, filename))

    # Security: prevent path traversal
    real_base = os.path.realpath(base_dir)
    real_path = os.path.realpath(full_path)
    if not real_path.startswith(real_base + os.sep) and real_path != real_base:
        return web.json_response({"error": "Path traversal denied"}, status=403)

    try:
        if sys.platform.startswith("win"):
            _reveal_windows(full_path, real_base)

        elif sys.platform == "darwin":
            if os.path.exists(full_path):
                subprocess.Popen(["open", "-R", full_path])
            else:
                subprocess.Popen(["open", os.path.dirname(full_path)])

        else:
            folder = os.path.dirname(full_path) if os.path.exists(full_path) else full_path
            if not os.path.isdir(folder):
                folder = real_base
            subprocess.Popen(["xdg-open", folder])

    except Exception as e:
        return web.json_response({"error": str(e)}, status=500)

    return web.json_response({"ok": True, "path": full_path})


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
