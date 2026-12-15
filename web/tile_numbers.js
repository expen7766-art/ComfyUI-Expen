import { app } from "../../scripts/app.js";

// Tile Numbers: hard-pin the range of the opacity slider.
//
// Why this is needed when min/max are already declared in INPUT_TYPES (python):
//   1. ComfyUI caches object_info in the browser - after updating the pack the
//      frontend may keep the old schema with min=0.05;
//   2. if two copies of the pack sit in custom_nodes, the one that wins may not be the one you edited;
//   3. LiteGraph itself sometimes persists widget options when a workflow loads.
// Patching options on an already-created widget sidesteps all of the above.

const MIN = 0;
const MAX = 1;
const STEP = 0.01;

const fix = (opts) => {
  if (!opts || typeof opts !== "object") return;
  opts.min = MIN;
  opts.max = MAX;
  opts.step = STEP;
};

app.registerExtension({
  name: "Expen.TileNumbers.OpacityRange",

  beforeRegisterNodeDef(nodeType, nodeData) {
    if (nodeData.name !== "Expen_TileNumbers") return;

    // node schema - patch it before widgets are built from it
    const required = nodeData.input?.required;
    const optional = nodeData.input?.optional;
    fix(required?.opacity?.[1]);
    fix(optional?.opacity?.[1]);

    // ...and again on the live widget, after it has been created
    const onCreated = nodeType.prototype.onNodeCreated;
    nodeType.prototype.onNodeCreated = function () {
      onCreated?.apply(this, arguments);
      const w = this.widgets?.find((x) => x.name === "opacity");
      if (!w) return;
      fix(w.options);
      if (w.options.min !== MIN) w.options.min = MIN; // options may be frozen
    };

    // loading/reloading a workflow also rebuilds the widgets
    const configure = nodeType.prototype.configure;
    nodeType.prototype.configure = function () {
      const r = configure?.apply(this, arguments);
      const w = this.widgets?.find((x) => x.name === "opacity");
      if (w) fix(w.options);
      return r;
    };
  },
});
