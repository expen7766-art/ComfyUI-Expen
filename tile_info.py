class ExpenTileInfo:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "info": ("STRING", {"forceInput": True}),
            },
        }

    RETURN_TYPES = ()
    FUNCTION = "run"
    CATEGORY = "Expen"
    OUTPUT_NODE = True

    def run(self, info=None):
        if not info or not str(info).strip():
            return {"ui": {"tile_info_text": ["__OFF__"]}}
        return {"ui": {"tile_info_text": [str(info)]}}

NODE_CLASS_MAPPINGS = {"Expen_TileInfo": ExpenTileInfo}
NODE_DISPLAY_NAME_MAPPINGS = {"Expen_TileInfo": "Tile Info"}