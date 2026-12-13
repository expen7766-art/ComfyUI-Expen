// ComfyUI-Expen — compatibility layer.
//
// Everything that touches ComfyUI frontend internals lives in this file.
// Every internal access is feature-detected: if a ComfyUI update removes
// something, the affected feature degrades gracefully instead of throwing.
// If a future update breaks the pack, this is the only file to fix.

import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";

export { app, api };

// ── Graph traversal ──────────────────────────────────────────────

export const rootGraph = () => app.rootGraph ?? app.graph;

const graphNodes = (graph) => graph?.nodes ?? graph?._nodes ?? [];

export const nodeClass = (node) => node?.comfyClass ?? node?.type ?? "";

/**
 * All nodes of the workflow, including nodes inside subgraphs.
 * execId is the id ComfyUI uses in execution events: "5" for a top-level
 * node, "12:5" for node 5 inside subgraph node 12.
 */
export function walkNodes(graph = rootGraph(), prefix = "", out = [], depth = 0) {
  if (!graph || depth > 32) return out;
  for (const node of graphNodes(graph)) {
    const execId = prefix + String(node.id);
    out.push({ node, execId });
    const sub = node?.subgraph;
    if (sub && typeof sub === "object") walkNodes(sub, execId + ":", out, depth + 1);
  }
  return out;
}

export function redraw() {
  try { app.canvas?.setDirty?.(true, true); } catch {}
  try { app.graph?.setDirtyCanvas?.(true, true); } catch {}
}

// ── Execution events ─────────────────────────────────────────────

/** Node ids carried by an `executing` / `executed` event (any frontend version). */
export function eventNodeIds(detail) {
  if (detail == null) return [];
  if (typeof detail !== "object") return [String(detail)];
  return [...new Set([detail.node, detail.display_node].filter((v) => v != null).map(String))];
}

/** `executing` with no node means the whole prompt has finished. */
export const isPromptDone = (detail) =>
  detail == null || (typeof detail === "object" && detail.node == null);

// Remember which nodes and which workflow tab each queued prompt belongs to,
// so a button can tell "my SaveImage is part of this run" from "someone
// else's run". Without this hook the pack falls back to per-node events.
const promptInfo = new Map(); // prompt_id -> { wf, ids:Set<string> }
const promptListeners = new Set();
let queueHooked = false;

export function hookQueuePrompt() {
  if (queueHooked || typeof api.queuePrompt !== "function") return;
  queueHooked = true;
  const original = api.queuePrompt.bind(api);
  api.queuePrompt = async function (...args) {
    const wf = workflowKey();
    const data = args.find((a) => a && typeof a === "object" && a.output && typeof a.output === "object");
    const ids = data ? new Set(Object.keys(data.output)) : null;
    const res = await original(...args);
    try {
      const pid = res?.prompt_id;
      if (pid && ids) {
        promptInfo.set(pid, { wf, ids });
        while (promptInfo.size > 50) promptInfo.delete(promptInfo.keys().next().value);
        for (const fn of promptListeners) fn(pid);
      }
    } catch {}
    return res;
  };
}

export const getPromptInfo = (pid) => promptInfo.get(pid) ?? null;
export const onPromptRegistered = (fn) => promptListeners.add(fn);

// ── UI helpers ───────────────────────────────────────────────────

export function toast(severity, summary, detail) {
  try {
    const t = app.extensionManager?.toast;
    if (t?.add) return t.add({ severity, summary, detail, life: 4000 });
  } catch {}
  (severity === "error" ? console.error : console.warn)(`[${summary}]`, detail);
}

export async function confirmDialog(title, message) {
  try {
    const dialog = app.extensionManager?.dialog;
    if (typeof dialog?.confirm === "function") {
      return (await dialog.confirm({ title, message, type: "default" })) === true;
    }
  } catch (e) {
    console.warn("[Expen] dialog.confirm failed, using window.confirm", e);
  }
  return window.confirm(`${title}\n\n${message}`);
}

// ── Workflow tabs ────────────────────────────────────────────────

export function activeWorkflow() {
  try {
    return app.extensionManager?.workflow?.activeWorkflow
        ?? app.workflowManager?.activeWorkflow   // older frontends
        ?? null;
  } catch {
    return null;
  }
}

/** Stable key of the active tab, used to keep per-tab state apart. */
export function workflowKey(wf = activeWorkflow()) {
  return wf?.path ?? wf?.key ?? "default";
}

/** "workflows/name.json" for a workflow saved on disk, otherwise null. */
export function workflowFilePath(wf) {
  if (!wf || wf.isTemporary === true || wf.isPersisted === false) return null;
  let p = wf.path ?? wf.key;
  if (typeof p !== "string" || !p) return null;
  p = p.replace(/\\/g, "/");
  if (!p.startsWith("workflows/")) p = "workflows/" + p;
  if (!p.toLowerCase().endsWith(".json")) p += ".json";
  return p;
}

/** Last saved version of the workflow: from disk, or the frontend's saved baseline. */
export async function readSavedWorkflow(wf) {
  const path = workflowFilePath(wf);
  if (!path) return null;
  try {
    const r = await api.fetchApi(`/userdata/${encodeURIComponent(path)}`, { cache: "no-store" });
    if (r.ok) return await r.json();
  } catch {}
  try {
    const base = wf.changeTracker?.initialState;
    if (base) return JSON.parse(JSON.stringify(base));
  } catch {}
  return null;
}

/** Load data into the SAME tab (no new tab), keep the camera, mark the tab clean. */
export async function loadIntoWorkflow(data, wf) {
  const ds = app.canvas?.ds;
  const view = ds ? { x: ds.offset[0], y: ds.offset[1], scale: ds.scale } : null;

  // Passing the tab's workflow object is what keeps the same tab.
  // Passing null would open the data as a new "Unsaved Workflow".
  await app.loadGraphData(data, true, true, wf);

  if (view && app.canvas?.ds) {
    app.canvas.ds.offset[0] = view.x;
    app.canvas.ds.offset[1] = view.y;
    app.canvas.ds.scale = view.scale;
  }

  // Current frontends reset the change tracker themselves; this covers older ones.
  const t = wf?.changeTracker;
  try { t?.checkState?.(); } catch {}
  try { t?.reset?.(); } catch {}
  try { if (wf?.isModified) wf.isModified = false; } catch {}
  try { if (wf && "unsaved" in wf && wf.unsaved) wf.unsaved = false; } catch {}

  redraw();
}

// ── Image previews ───────────────────────────────────────────────

// Input images are small and losing them is confusing: keep their previews.
const KEEP_PREVIEW = /^LoadImage/;

function dropNodeImages(node) {
  const had = !!(node.imgs?.length || node.images?.length);
  if (Array.isArray(node.imgs)) {
    for (const img of node.imgs) { try { img.removeAttribute?.("src"); } catch {} }
  }

  // Empty the arrays but keep them arrays. These fields are part of the
  // frontend's node contract: extensions read `node.images.length` and throw
  // on undefined. rgthree's Image Comparer kept its slider in a broken state
  // permanently after being handed undefined here.
  try { if (Array.isArray(node.imgs)) node.imgs.length = 0; } catch {}
  try { if (Array.isArray(node.images)) node.images.length = 0; } catch {}

  // imageIndex / overIndex are navigation state, not image data. Resetting
  // them used to break the compare slider while clearing nothing extra.
  return had;
}

function revokeBlobs(value) {
  for (const u of Array.isArray(value) ? value : [value]) {
    if (typeof u === "string" && u.startsWith("blob:")) {
      try { URL.revokeObjectURL(u); } catch {}
    }
  }
}

function sweep(storeName, keepKeys, revoke) {
  let store;
  try { store = app[storeName]; } catch { return; }
  if (!store || typeof store !== "object") return;
  for (const k of Object.keys(store)) {
    if (keepKeys.has(k)) continue;
    if (revoke) revokeBlobs(store[k]);
    try { delete store[k]; } catch {}
  }
}

/**
 * Remove image previews from every node (subgraphs included).
 * Files on disk and the server cache are not touched.
 * Returns the number of nodes that had a preview.
 */
export function clearAllPreviews() {
  const keepKeys = new Set();
  let cleared = 0;

  for (const { node, execId } of walkNodes()) {
    if (KEEP_PREVIEW.test(nodeClass(node))) {
      keepKeys.add(execId);
      keepKeys.add(String(node.id));
      if (node.graph?.id) keepKeys.add(`${node.graph.id}:${node.id}`);
      continue;
    }
    if (dropNodeImages(node)) cleared++;
  }

  // Outputs the frontend re-draws previews from. Without this the previews
  // come back on the next canvas redraw.
  sweep("nodeOutputs", keepKeys, false);
  // Live sampler previews (blob URLs) — revoke to free memory right away.
  sweep("nodePreviewImages", keepKeys, true);

  redraw();
  return cleared;
}

// ── Graph collections ────────────────────────────────────────────
// Public names first; the underscore names are the fallback for older frontends.

export const allNodes = (graph = app.graph) => graphNodes(graph);

export const allGroups = (graph = app.graph) => graph?.groups ?? graph?._groups ?? [];

/** [x, y, w, h] of a group. Newer frontends expose boundingRect, older ones _bounding. */
export const groupBounds = (g) => {
  const b = g.boundingRect ?? g._bounding;
  return b ? [b[0], b[1], b[2], b[3]] : [g.pos[0], g.pos[1], g.size[0], g.size[1]];
};

export const isOutputNode = (n) =>
  !!(n.constructor?.nodeData?.output_node ?? n.constructor?.output_node);

export const isActiveNode = (n) => n.mode === 0 || n.mode === undefined;