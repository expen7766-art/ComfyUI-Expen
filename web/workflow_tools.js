import {
  app, toast, confirmDialog, activeWorkflow, workflowFilePath,
  readSavedWorkflow, loadIntoWorkflow, clearAllPreviews,
} from "./compat.js";

const NODE = "Expen_WorkflowTools";

function makeButton(label, color) {
  const btn = document.createElement("button");
  btn.textContent = label;
  btn.style.cssText =
    `flex:1;min-height:0;width:100%;border:none;border-radius:10px;background:${color};` +
    "color:#fff;font-family:sans-serif;font-weight:bold;cursor:pointer;" +
    "overflow:hidden;white-space:nowrap;transition:filter .15s;";
  btn.onmouseenter = () => { if (!btn.disabled) btn.style.filter = "brightness(1.15)"; };
  btn.onmouseleave = () => { btn.style.filter = ""; };
  return btn;
}

function onClear() {
  const n = clearAllPreviews();
  toast(n ? "success" : "info", "Clear Previews",
        n ? `Cleared previews on ${n} node(s)` : "No previews to clear");
}

async function onRevert(btn) {
  if (btn.disabled) return;

  const wf = activeWorkflow();
  const path = workflowFilePath(wf);
  if (!path) {
    return toast("warn", "Revert to Saved",
                 "This workflow has never been saved, so there is nothing to revert to.");
  }
  const name = path.replace(/^workflows\//, "");

  const ok = await confirmDialog(
    "Revert to Saved",
    `Reload "${name}" from its last save?\nAll unsaved changes will be lost.`
  );
  if (!ok) return;

  btn.disabled = true;
  btn.style.opacity = "0.6";
  try {
    const data = await readSavedWorkflow(wf);
    if (!data) throw new Error("Could not read the saved workflow.");
    await loadIntoWorkflow(data, wf);
    toast("success", "Revert to Saved", `Reverted to "${name}"`);
  } catch (e) {
    console.error("[Revert to Saved]", e);
    toast("error", "Revert to Saved", String(e?.message ?? e));
  } finally {
    // After a successful revert this node is re-created; resetting is harmless.
    btn.disabled = false;
    btn.style.opacity = "";
  }
}

app.registerExtension({
  name: "Expen.WorkflowTools",

  async beforeRegisterNodeDef(nodeType, nodeData) {
    if (nodeData.name !== NODE) return;

    const onCreated = nodeType.prototype.onNodeCreated;
    nodeType.prototype.onNodeCreated = function () {
      onCreated?.apply(this, arguments);

      const box = document.createElement("div");
      box.style.cssText =
        "width:100%;height:100%;box-sizing:border-box;display:flex;flex-direction:column;gap:6px;";

      const clearBtn = makeButton("🧹 Clear Previews", "#2d6a9f");
      const revertBtn = makeButton("↺ Revert to Saved", "#9f5a2d");
      clearBtn.onclick = onClear;
      revertBtn.onclick = () => onRevert(revertBtn);
      box.append(clearBtn, revertBtn);

      this.addDOMWidget("workflow_tools", "workflow_tools", box, {
        serialize: false,
        getMinHeight: () => 80,
      });
      this.setSize([260, 130]);

      // Scale the font with the node size, like the other Expen buttons.
      new ResizeObserver(() => {
        const h = clearBtn.clientHeight, w = clearBtn.clientWidth;
        if (!h || !w) return;
        const size = Math.max(10, Math.min(h * 0.4, w / 11)) + "px";
        clearBtn.style.fontSize = size;
        revertBtn.style.fontSize = size;
      }).observe(box);
    };
  },
});
