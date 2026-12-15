import { app } from "../../scripts/app.js";
import { allNodes, allGroups, groupBounds, nodeClass } from "./compat.js";

const bounds = groupBounds;

const center = (n) => [n.pos[0] + n.size[0] / 2, n.pos[1] + n.size[1] / 2];

const inside = (n, g) => {
  const [x, y, w, h] = bounds(g);
  const [cx, cy] = center(n);
  return cx >= x && cx <= x + w && cy >= y && cy <= y + h;
};

const findSource = (node) => {
  const w = node.widgets?.find((x) => x.name === "source");
  const t = (w?.value || "").trim();
  const nodes = allNodes();

  if (t) {
    if (/^\d+$/.test(t)) return app.graph.getNodeById(Number(t));
    return nodes.find((n) => (n.title || "").toLowerCase() === t.toLowerCase());
  }

  let cands = nodes.filter((n) => n !== node && nodeClass(n) === "PreviewImage");
  if (!cands.length) return null;

  const groups = allGroups()
    .filter((g) => inside(node, g))
    .sort((a, b) => bounds(a)[2] * bounds(a)[3] - bounds(b)[2] * bounds(b)[3]);
  if (groups.length) {
    const inGroup = cands.filter((n) => inside(n, groups[0]));
    if (inGroup.length) cands = inGroup;
  }

  const [cx, cy] = center(node);
  cands.sort((a, b) => {
    const da = Math.hypot(center(a)[0] - cx, center(a)[1] - cy);
    const db = Math.hypot(center(b)[0] - cx, center(b)[1] - cy);
    return da - db;
  });
  return cands[0];
};

/**
 * How many tiles are currently available from the source.
 * First we look at the rendered previews; if there are none (Clear Previews pressed,
 * workflow only just opened), we take the count from the last execution result -
 * that stays available even without previews.
 */
const countOf = (src) => {
  const imgs = src.imgs ?? src.images;
  if (Array.isArray(imgs) && imgs.length) return imgs.length;

  const out = app.nodeOutputs?.[String(src.id)] ?? app.nodeOutputs?.[src.id];
  const files = out?.images;
  return Array.isArray(files) ? files.length : 0;
};

// Poll interval. 500 ms = half a second of worst-case update lag;
// once the source is cached, one tick is just a couple of field comparisons,
// so 500 (or even 250) ms costs practically nothing on the CPU.
const TICK_MS = 500;

// findSource() walks every node and group - on a large graph that is tens of
// microseconds, but why pay it twice a second. The graph rarely changes,
// so we keep the resolved source and invalidate the cache on graph events.
let generation = 0;
const bump = () => { generation++; };

const hookGraph = () => {
  const g = app.graph;
  if (!g || g.__expenTileHooked) return;
  g.__expenTileHooked = true;
  for (const ev of ["onNodeAdded", "onNodeRemoved", "onConnectionsChange", "onNodeTitleChanged"]) {
    const orig = g[ev];
    g[ev] = function () {
      bump();
      return orig?.apply(this, arguments);
    };
  }
};

app.registerExtension({
  name: "Expen.SelectedTile",
  async beforeRegisterNodeDef(nodeType, nodeData) {
    if (nodeData.name !== "Expen_SelectedTile") return;

    const onCreated = nodeType.prototype.onNodeCreated;
    nodeType.prototype.onNodeCreated = function () {
      onCreated?.apply(this, arguments);
      const node = this;
      node._lastKey = null;
      node._src = null;
      node._srcGraph = null;
      node._gen = -1;
      hookGraph();

      // manually editing source must invalidate the source cache
      const srcW = node.widgets?.find((w) => w.name === "source");
      if (srcW) {
        const cb = srcW.callback;
        srcW.callback = function () {
          bump();
          return cb?.apply(this, arguments);
        };
      }

      node._timer = setInterval(() => {
        if (!node.graph || document.hidden) return;

        // re-resolve the source only when the graph actually changed
        const prev = node._src;
        if (!prev || node._gen !== generation || node._srcGraph !== node.graph || !prev.graph) {
          hookGraph();
          const found = findSource(node) || null;
          node._src = found;
          node._srcGraph = node.graph;
          node._gen = generation;
          if (found !== prev) node._lastKey = null; // different source - different index
          if (!found) return;
        }
        const src = node._src;
        const idx = src.imageIndex;
        if (typeof idx !== "number") {
          node._lastKey = null; // grid (nothing selected)
          return;
        }

        // The key includes the tile count: when the grid changes (resize, different
        // tiles_per_side) the batch is replaced wholesale, imageIndex stays the same,
        // and a single index is not enough to compare.
        const count = countOf(src);
        if (!count) return; // previews not in yet - nothing to clamp against

        // The index may be left over from a previous grid that had more tiles.
        // Without clamping to the bounds Steudio crashes on image_tiles[tile - 1].
        const clamped = Math.min(Math.max(idx, 0), count - 1);
        const key = `${clamped}:${count}`;
        if (key === node._lastKey) return;
        node._lastKey = key;

        const tile = node.widgets?.find((w) => w.name === "tile");
        const start = node.widgets?.find((w) => w.name === "start_number");
        if (!tile) return;
        tile.value = clamped + Number(start?.value ?? 1);
        tile.callback?.(tile.value);
        node.setDirtyCanvas(true, true);
      }, TICK_MS);
    };

    const onRemoved = nodeType.prototype.onRemoved;
    nodeType.prototype.onRemoved = function () {
      clearInterval(this._timer);
      onRemoved?.apply(this, arguments);
    };
  },
});