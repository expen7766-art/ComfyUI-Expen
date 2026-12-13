# ComfyUI-Expen

Custom nodes for ComfyUI that help run and review large multi-stage workflows
(upscalers, tiling, comparison).

## Nodes

| Node | What it does |
|---|---|
| **Run Button** | Runs the output nodes of a group, or the outputs downstream of the button, from one click. `target` takes a group title or a node id/title. |
| **Open Folder** | Shows the last file saved by a target Save Image node. Enabled only after that node has finished. The button shows `waiting…`, `wait…` while the target is running, and the file name when ready. Click opens Explorer / Finder with the file selected. |
| **Workflow Tools** | **Clear Previews** removes image previews from all nodes (files on disk are not touched). **Revert to Saved** reloads the last saved version of the current workflow into the same tab, after confirmation. |
| **Tile Size Optimization** | Finds a tile size, grid and final resolution for tiled upscaling. Tile math adapted from ComfyUI_Steudio (GPL-3.0), see Credits. |
| **Tile Numbers** | Draws tile numbers on a batch of tiles. |
| **Tile Brightness Match** | Matches per-tile brightness to a reference image. |
| **Tile Info** | Shows the tile-size report next to the upscaler. |
| **Selected Tile** | Follows the image selected in a Preview Image node and outputs its tile number. |

## Installation

Copy the folder into `ComfyUI/custom_nodes/` or install through ComfyUI Manager.

Python dependencies (`numpy`, `Pillow>=10.1`) are listed in `requirements.txt`.
`torch` is provided by ComfyUI.

## Compatibility

Tested on Windows 10/11.

The frontend parts use a few ComfyUI internals. They are isolated in
`web/compat.js`. If a ComfyUI update breaks a feature, that file is the only
one that needs to change. Features that depend on an unavailable internal
report a message instead of failing silently.

## Tile guard

Tile numbers go stale. A workflow can hold a tile number from a larger grid,
and the tiler then fails on the first run after the grid shrinks: `IndexError`
in Steudio, `ValueError` in Hildegard. Nothing on the canvas says which number
is safe, so the pack settles it at execution time instead.

`tile_guard.py` installs a small wrapper around the tile-consuming nodes of
**ComfyUI_Steudio** and **42lux-Hildegard-Refiner** when ComfyUI starts. If the
number handed to such a node is above the tile count of the current run, it is
lowered to the last valid tile. `0` keeps its meaning of *all tiles* and is
never touched. The count comes from `dac_data` (`grid_x * grid_y`), which both
packs provide, so there is nothing to connect and no extra node to add.

The guard is silent by design: it does not change widgets, does not mark the
workflow modified, and needs no attention. One line in the server console
records each adjustment:

```
[ComfyUI-Expen] tile 18 is beyond the 4 tiles of this run, using 4
```

At startup it prints one line per node it wrapped, for example
`tile range guard active for Divide_Image_Select`. If a pack is absent or
changes its node signature, nothing is wrapped and behaviour is exactly as
before.

## Platform notes

- **Open Folder** selects the file on Windows and macOS. On Linux it opens the
  folder only, because `xdg-open` cannot select a file.
- The endpoint `/expen/open_folder` only accepts file names and folders inside
  ComfyUI's output, input and temp folders. If ComfyUI runs with `--listen`,
  anyone on the network can call it, so this is limited to trusted networks.

## Credits

- **Tile Size Optimization** uses tile-grid math adapted from
  [ComfyUI_Steudio](https://github.com/Steudio/ComfyUI_Steudio) by Steudio (GPL-3.0).
- Tile sizes follow [ComfyUI-42lux-Hildegard-Refiner](https://github.com/42lux/ComfyUI-42lux-Hildegard-Refiner) by 42lux.
- Details are in [NOTICE.md](NOTICE.md).

## License

GNU General Public License v3.0. See [LICENSE](LICENSE).
