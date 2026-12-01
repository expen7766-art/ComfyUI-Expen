import os
import subprocess
import sys

import folder_paths
from aiohttp import web
from server import PromptServer

# Characters that never belong in an output file name and could break the
# explorer command line on Windows. Names containing them are rejected.
_BAD_CHARS = set('"<>|&^%\r\n\x00')


def _clean(value: str) -> bool:
    return not any(c in _BAD_CHARS for c in value)


def _is_inside(base: str, path: str) -> bool:
    try:
        return os.path.commonpath([base, path]) == base
    except ValueError:  # different drives on Windows
        return False


def _reveal(full_path: str, exists: bool) -> None:
    """Open the file's folder, selecting the file when it exists."""
    if sys.platform.startswith("win"):
        if exists:
            # No shell=True: the string goes straight to CreateProcess, so
            # cmd.exe never parses the path. Quotes are what explorer expects.
            subprocess.Popen('explorer /select,"' + full_path + '"')
        else:
            folder = os.path.dirname(full_path)
            subprocess.Popen('explorer "' + (folder if os.path.isdir(folder) else folder_paths.get_output_directory()) + '"')
    elif sys.platform == "darwin":
        if exists:
            subprocess.Popen(["open", "-R", full_path])
        else:
            subprocess.Popen(["open", os.path.dirname(full_path)])
    else:
        # xdg-open cannot select a file, so it opens the folder only.
        subprocess.Popen(["xdg-open", os.path.dirname(full_path)])


@PromptServer.instance.routes.post("/expen/open_folder")
async def open_folder(request):
    try:
        data = await request.json()
    except Exception:
        return web.json_response({"error": "Invalid JSON"}, status=400)
    if not isinstance(data, dict):
        return web.json_response({"error": "Body must be an object"}, status=400)

    filename = data.get("filename") or ""
    subfolder = data.get("subfolder") or ""
    file_type = data.get("type") or "output"

    if not isinstance(filename, str) or not filename:
        return web.json_response({"error": "filename is required"}, status=400)
    if not isinstance(subfolder, str) or not isinstance(file_type, str):
        return web.json_response({"error": "Invalid parameters"}, status=400)
    if not _clean(filename) or not _clean(subfolder):
        return web.json_response({"error": "Invalid characters in name"}, status=400)
    if os.path.basename(filename) != filename:
        return web.json_response({"error": "filename must not contain folders"}, status=400)

    base_dir = folder_paths.get_directory_by_type(file_type)
    if base_dir is None:
        return web.json_response({"error": "Unknown type"}, status=400)

    full_path = os.path.normpath(os.path.join(base_dir, subfolder, filename))

    # The result must stay inside the ComfyUI folder of this type.
    if not _is_inside(os.path.realpath(base_dir), os.path.realpath(full_path)):
        return web.json_response({"error": "Path outside the output folder"}, status=403)

    try:
        _reveal(full_path, os.path.isfile(full_path))
    except OSError as e:
        print(f"[ComfyUI-Expen] open_folder failed: {e}")
        return web.json_response({"error": "Could not open the folder"}, status=500)

    return web.json_response({"ok": True})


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
    FUNCTION = "run"
    CATEGORY = "Expen"
    OUTPUT_NODE = False

    def run(self, target=""):
        return ()


NODE_CLASS_MAPPINGS = {"Expen_OpenFolder": ExpenOpenFolder}
NODE_DISPLAY_NAME_MAPPINGS = {"Expen_OpenFolder": "Open Folder"}
