# Third-party notices

## ComfyUI_Steudio (Steudio)
- Repository: https://github.com/Steudio/ComfyUI_Steudio
- License: GNU GPL v3.0
- Used in: `tile_size.py` (`Tile Size Optimization`). The tile-grid solver
  (`_plan`) and the overlap / tile-size tables are adapted from the Steudio
  "Plan" calculation.

## ComfyUI-42lux-Hildegard-Refiner (42lux)
- Repository: https://github.com/42lux/ComfyUI-42lux-Hildegard-Refiner
- Used as a reference for the tile sizes (Hildegard = 16 px step, Steudio = 8 px
  step) and for the grid approach built on the Steudio solver. The Hildegard
  LoRA and reference-latent scheme are NOT included in this pack.

Because the adapted code comes from a GPL-3.0 project, this whole pack is
distributed under GPL-3.0 (see `LICENSE`).
