import { app } from "../../scripts/app.js";
import {
  allNodes, allGroups, groupBounds, isOutputNode, isActiveNode, toast as compatToast,
} from "./compat.js";

const isOutput = isOutputNode;
const isActive = isActiveNode;

const bounds = groupBounds;

const center = (n) => [n.pos[0] + n.size[0] / 2, n.pos[1] + n.size[1] / 2];

const inside = (n, g) => {
  const [x, y, w, h] = bounds(g);
  const [cx, cy] = center(n);
  return cx >= x && cx <= x + w && cy >= y && cy <= y + h;
};

const groupOf = (node) => {
  const groups = allGroups().filter((g) => inside(node, g));
  groups.sort((a, b) => bounds(a)[2] * bounds(a)[3] - bounds(b)[2] * bounds(b)[3]);
  return groups[0] || null;
};

const downstreamOutputs = (start) => {
  const seen = new Set();
  const result = [];
  const stack = [start];
  while (stack.length) {
    const n = stack.pop();
    if (seen.has(n.id)) continue;
    seen.add(n.id);
    if (isOutput(n) && isActive(n)) result.push(n);
    for (const out of n.outputs || []) {
      for (const lid of out.links || []) {
        const link = app.graph.links[lid];
        const t = link && app.graph.getNodeById(link.target_id);
        if (t) stack.push(t);
      }
    }
  }
  return result;
};

// возвращает { label, nodes } или { error }
const resolve = (btnNode) => {
  const w = btnNode.widgets?.find((x) => x.name === "target");
  const t = (w?.value || "").trim();
  const groups = allGroups();

  if (!t) {
    const g = groupOf(btnNode);
    if (!g) return { error: "Put the button inside a group or fill in target" };
    return { label: g.title, group: g };
  }
  const g = groups.find((x) => (x.title || "").toLowerCase() === t.toLowerCase());
  if (g) return { label: g.title, group: g };

  let node = /^\d+$/.test(t) ? app.graph.getNodeById(Number(t)) : null;
  if (!node) {
    node = allNodes().find(
      (n) => (n.title || "").toLowerCase() === t.toLowerCase()
    );
  }
  if (node) return { label: node.title || `#${node.id}`, node };
  return { error: `Target "${t}" not found` };
};

const toast = (severity, detail) => {
  const tm = app.extensionManager?.toast;
  if (tm) tm.add({ severity, summary: "Run Button", detail, life: 4000 });
  else console.warn("[Run Button]", detail);
};

app.registerExtension({
  name: "Expen.RunButton",
  async beforeRegisterNodeDef(nodeType, nodeData) {
    if (nodeData.name !== "Expen_RunButton") return;

    const onCreated = nodeType.prototype.onNodeCreated;
    nodeType.prototype.onNodeCreated = function () {
      onCreated?.apply(this, arguments);
      const node = this;

      const btn = document.createElement("button");
      btn.style.cssText =
        "width:100%;height:100%;box-sizing:border-box;border:none;" +
        "border-radius:10px;background:#2e9e4f;color:#fff;cursor:pointer;" +
        "font-family:sans-serif;font-weight:bold;display:flex;" +
        "flex-direction:column;align-items:center;justify-content:center;" +
        "gap:4px;overflow:hidden;white-space:nowrap;";
      const main = document.createElement("div");
      main.textContent = "▶ RUN";
      const sub = document.createElement("div");
      sub.style.cssText = "font-weight:normal;opacity:.85;";
      btn.append(main, sub);
      this.runBtn = { btn, main, sub };

      btn.onmouseenter = () => (btn.style.background = "#38b85e");
      btn.onmouseleave = () => (btn.style.background = "#2e9e4f");

      btn.onclick = async () => {
        const r = resolve(node);
        if (r.error) return toast("warn", r.error);

        let outs;
        if (r.group) {
          outs = allNodes().filter(
            (n) => n !== node && inside(n, r.group) && isOutput(n) && isActive(n)
          );
        } else {
          outs = downstreamOutputs(r.node);
        }
        if (!outs.length) return toast("warn", `No active output nodes for "${r.label}"`);

        btn.style.background = "#d9a400";
        try {
          await app.queuePrompt(0, 1, outs.map((n) => String(n.id)));
        } catch (e) {
          console.error(e);
          toast("error", String(e));
        }
        setTimeout(() => (btn.style.background = "#2e9e4f"), 300);
      };

      this.addDOMWidget("run_button", "run_button", btn, {
        serialize: false,
        getMinHeight: () => 40,
      });
      this.setSize([260, 130]);
      this.computeSize = () => [100, 80];

      const fit = () => {
        const h = btn.clientHeight;
        const w = btn.clientWidth;
        if (!h || !w) return;
        const size = Math.max(10, Math.min(h * 0.38, w / 5));
        main.style.fontSize = size + "px";
        sub.style.fontSize = Math.max(8, size * 0.4) + "px";
      };
      new ResizeObserver(fit).observe(btn);
    };

    const onDraw = nodeType.prototype.onDrawForeground;
    nodeType.prototype.onDrawForeground = function () {
      onDraw?.apply(this, arguments);
      const now = performance.now();
      if (this._lastLabel && now - this._lastLabel < 400) return;
      this._lastLabel = now;
      const r = resolve(this);
      const text = r.error ? "no target" : r.label;
      if (this.runBtn && this.runBtn.sub.textContent !== text) {
        this.runBtn.sub.textContent = text;
      }
    };
  },
});