import importlib
import os
import pkgutil
import traceback

__version__ = "1.0.2"

NODE_CLASS_MAPPINGS = {}
NODE_DISPLAY_NAME_MAPPINGS = {}
WEB_DIRECTORY = "./web"

# The path is logged on startup: if edits to a file "do not take effect",
# the first thing to check is that the server loads this exact folder.
print(f"[ComfyUI-Expen] v{__version__} loaded from {os.path.dirname(os.path.abspath(__file__))}")

for _, name, _ in pkgutil.iter_modules(__path__):
    try:
        module = importlib.import_module(f".{name}", __name__)
    except Exception:
        # One broken module must not take the other nodes down with it.
        print(f"[ComfyUI-Expen] module '{name}' failed to load, skipping it:")
        print(traceback.format_exc())
        continue
    NODE_CLASS_MAPPINGS.update(getattr(module, "NODE_CLASS_MAPPINGS", {}))
    NODE_DISPLAY_NAME_MAPPINGS.update(getattr(module, "NODE_DISPLAY_NAME_MAPPINGS", {}))

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "WEB_DIRECTORY"]
