import importlib
import os
import pkgutil
import traceback

__version__ = "1.0.3"

NODE_CLASS_MAPPINGS = {}
NODE_DISPLAY_NAME_MAPPINGS = {}
WEB_DIRECTORY = "./web"

# РџСѓС‚СЊ РїРµС‡Р°С‚Р°РµС‚СЃСЏ РІ Р»РѕРі РїСЂРё СЃС‚Р°СЂС‚Рµ: РµСЃР»Рё РїСЂР°РІРєРё РІ С„Р°Р№Р»Рµ "РЅРµ РїСЂРёРјРµРЅСЏСЋС‚СЃСЏ",
# РїРµСЂРІС‹Рј РґРµР»РѕРј РЅР°РґРѕ СѓР±РµРґРёС‚СЊСЃСЏ, С‡С‚Рѕ СЃРµСЂРІРµСЂ РіСЂСѓР·РёС‚ РёРјРµРЅРЅРѕ СЌС‚Сѓ РїР°РїРєСѓ.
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
