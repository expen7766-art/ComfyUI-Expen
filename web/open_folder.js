import {
  app, api, walkNodes, nodeClass, eventNodeIds, isPromptDone,
  hookQueuePrompt, getPromptInfo, onPromptRegistered, workflowKey, toast,
} from "./compat.js";

const NODE = "Expen_OpenFolder";

// ── Shared state ─────────────────────────────────────────────────────────────
// Kept outside the nodes, so it survives anything that re-creates nodes:
// Revert to Saved, switching workflow tabs, Clear Previews.
// Keys are "<workflow tab>|<execution id of the SaveImage>".

const results = new Map(); // key -> { filename, subfolder, type, count }
const waiting = new Set(); // keys of SaveImage nodes queued in the current run
let runPid = null;         // prompt currently executing
let runWf = null;          // tab that queued it

const k = (wf, id) => `${wf}|${id}`;

function markPromptNodes(pid) {
  const info = getPromptInfo(pid);
  if (!info) return false;
  runWf = info.wf;
  for (const id of info.ids) waiting.add(k(runWf, id));
  return true;
}

// ── Target lookup ────────────────────────────────────────────────────────────
// Accepts an execution id ("5", or "12:5" inside a subgraph), a bare node id
// if it is unique, or the node title (case-insensitive).

function resolveTarget(btnNode) {
  const w = btnNode.widgets?.find((x) => x.name === "target");
  const t = String(w?.value ?? "").trim();
  if (!t) return null;

  const all = walkNodes();
  const exact = all.find((e) => e.execId === t);
  if (exact) return exact;

  const byId = all.filter((e) => String(e.node.id) === t);
  if (byId.length === 1) return byId[0];

  const lc = t.toLowerCase();
  return all.find((e) => e.node !== btnNode && (e.node.title ?? "").toLowerCase() === lc) ?? null;
}

function stateOf(btnNode) {
  const tgt = resolveTarget(btnNode);
  if (!tgt) return { kind: "none" };
  const key = k(workflowKey(), tgt.execId);
  if (waiting.has(key)) return { kind: "wait" };
  const r = results.get(key);
  return r ? { kind: "ready", r } : { kind: "idle" };
}

function repaintAll() {
  for (const { node } of walkNodes()) {
    if (nodeClass(node) === NODE) node._ofRepaint?.();
  }
}

// ── Event handling (registered once, not per node) ───────────────────────────

function extractImages(output) {
  if (!output) return null;
  if (Array.isArray(output.images) && output.images.length) return output.images;
  return Object.values(output).find((v) => Array.isArray(v) && v[0]?.filename) ?? null;
}

function setupListeners() {
  hookQueuePrompt();

  api.addEventListener("execution_start", (e) => {
    runPid = e.detail?.prompt_id ?? null;
    runWf = workflowKey();
    waiting.clear();
    if (runPid) markPromptNodes(runPid);
    repaintAll();
  });

  // The queue response can arrive after execution_start — catch up then.
  onPromptRegistered((pid) => {
    if (pid === runPid && markPromptNodes(pid)) repaintAll();
  });

  // Cached nodes are not re-executed: their previous result is still valid.
  api.addEventListener("execution_cached", (e) => {
    const wf = runWf ?? workflowKey();
    for (const id of e.detail?.nodes ?? []) waiting.delete(k(wf, String(id)));
    repaintAll();
  });

  // Fallback for frontends where the queue hook is unavailable.
  api.addEventListener("executing", (e) => {
    if (isPromptDone(e.detail)) return finishRun();
    const wf = runWf ?? workflowKey();
    for (const id of eventNodeIds(e.detail)) waiting.add(k(wf, id));
    repaintAll();
  });

  api.addEventListener("executed", (e) => {
    const d = e.detail;
    const wf = runWf ?? workflowKey();
    const images = extractImages(d?.output);
    for (const id of eventNodeIds(d)) {
      const key = k(wf, id);
      waiting.delete(key);
      if (images?.length) {
        const last = images[images.length - 1];
        results.set(key, {
          filename: last.filename,
          subfolder: last.subfolder ?? "",
          type: last.type ?? "output",
          count: images.length,
        });
      }
    }
    repaintAll();
  });

  for (const ev of ["execution_success", "execution_error", "execution_interrupted"]) {
    api.addEventListener(ev, finishRun);
  }
}

function finishRun() {
  waiting.clear();
  runPid = null;
  repaintAll();
}

// ── Node UI ──────────────────────────────────────────────────────────────────

function buildButton(node) {
  const btn = document.createElement("button");
  btn.style.cssText =
    "width:100%;height:100%;box-sizing:border-box;border:none;" +
    "border-radius:10px;color:#fff;font-family:sans-serif;font-weight:bold;" +
    "display:flex;flex-direction:column;align-items:center;justify-content:center;" +
    "gap:4px;overflow:hidden;white-space:nowrap;transition:background .15s;";

  const main = document.createElement("div");
  main.textContent = "📂 Open Folder";
  const sub = document.createElement("div");
  sub.style.cssText = "font-weight:normal;opacity:.85;max-width:95%;overflow:hidden;text-overflow:ellipsis;";
  btn.append(main, sub);

  let lastSig = "";
  // Four clearly different states:
  //   none  - target missing (grey)
  //   idle  - target found, has not run yet in this session (neutral slate)
  //   wait  - target is running right now (amber)
  //   ready - result available, click opens the folder (green)
  const VIEW = {
    none:  { bg: "#555",    text: () => "no target" },
    idle:  { bg: "#4a5563", text: () => "not run yet" },
    wait:  { bg: "#b87a00", text: () => "running…" },
    ready: { bg: "#2e9e4f", text: (s) => s.r.filename + (s.r.count > 1 ? ` (+${s.r.count - 1})` : "") },
  };

  node._ofRepaint = () => {
    const s = stateOf(node);
    const v = VIEW[s.kind];
    const text = v.text(s);
    const sig = s.kind + "|" + text;
    if (sig === lastSig) return;
    lastSig = sig;
    btn.style.background = v.bg;
    btn.style.cursor = s.kind === "ready" ? "pointer" : "default";
    btn.disabled = s.kind !== "ready";
    sub.textContent = text;
    node._ofState = s;
  };

  btn.onmouseenter = () => { if (!btn.disabled) btn.style.filter = "brightness(1.15)"; };
  btn.onmouseleave = () => { btn.style.filter = ""; };

  btn.onclick = async () => {
    const s = stateOf(node);
    if (s.kind !== "ready") return;
    try {
      const resp = await api.fetchApi("/expen/open_folder", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ filename: s.r.filename, subfolder: s.r.subfolder, type: s.r.type }),
      });
      const json = await resp.json().catch(() => ({}));
      if (!json.ok) toast("error", "Open Folder", json.error || "Could not open folder");
    } catch (e) {
      toast("error", "Open Folder", String(e?.message ?? e));
    }
  };

  const fit = () => {
    const h = btn.clientHeight, w = btn.clientWidth;
    if (!h || !w) return;
    const size = Math.max(10, Math.min(h * 0.32, w / 6));
    main.style.fontSize = size + "px";
    sub.style.fontSize = Math.max(8, size * 0.55) + "px";
  };
  new ResizeObserver(fit).observe(btn);

  return btn;
}

app.registerExtension({
  name: "Expen.OpenFolder",

  setup() {
    setupListeners();
  },

  async beforeRegisterNodeDef(nodeType, nodeData) {
    if (nodeData.name !== NODE) return;

    const onCreated = nodeType.prototype.onNodeCreated;
    nodeType.prototype.onNodeCreated = function () {
      onCreated?.apply(this, arguments);

      const btn = buildButton(this);
      this.addDOMWidget("open_folder_btn", "open_folder_btn", btn, {
        serialize: false,
        getMinHeight: () => 40,
      });
      this.setSize([260, 110]);

      // Re-check as soon as the target field is edited.
      const tw = this.widgets?.find((w) => w.name === "target");
      if (tw) {
        const cb = tw.callback;
        tw.callback = (...a) => { const r = cb?.apply(tw, a); this._ofRepaint?.(); return r; };
      }

      // Path is restored from the shared state: works after revert / tab switch.
      requestAnimationFrame(() => this._ofRepaint?.());
    };

    const onConfigure = nodeType.prototype.onConfigure;
    nodeType.prototype.onConfigure = function () {
      const r = onConfigure?.apply(this, arguments);
      requestAnimationFrame(() => this._ofRepaint?.());
      return r;
    };

    // Cheap periodic refresh: picks up a renamed / deleted target node.
    const onDraw = nodeType.prototype.onDrawForeground;
    nodeType.prototype.onDrawForeground = function () {
      onDraw?.apply(this, arguments);
      const now = performance.now();
      if (now - (this._ofLastCheck ?? 0) < 750) return;
      this._ofLastCheck = now;
      this._ofRepaint?.();
    };
  },
});
