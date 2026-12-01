class ExpenRunButton:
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

    def run(self, target=""):
        return ()

NODE_CLASS_MAPPINGS = {"Expen_RunButton": ExpenRunButton}
NODE_DISPLAY_NAME_MAPPINGS = {"Expen_RunButton": "Run Button"}