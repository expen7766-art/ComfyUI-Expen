class ExpenSelectedTile:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "tile": ("INT", {"default": 1, "min": 0, "max": 9999}),
                "start_number": ("INT", {"default": 1, "min": 0, "max": 9999}),
            },
            "optional": {
                "source": ("STRING", {"default": ""}),
            },
        }

    RETURN_TYPES = ("INT",)
    RETURN_NAMES = ("tile_number",)
    FUNCTION = "run"
    CATEGORY = "Expen"

    def run(self, tile, start_number=1, source=""):
        return (int(tile),)

NODE_CLASS_MAPPINGS = {"Expen_SelectedTile": ExpenSelectedTile}
NODE_DISPLAY_NAME_MAPPINGS = {"Expen_SelectedTile": "Selected Tile"}