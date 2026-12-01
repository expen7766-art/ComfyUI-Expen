import { app } from "../../scripts/app.js";

const isOffMode = (m) => m === 2 || m === 4; // 2 = Mute, 4 = Bypass

app.registerExtension({
  name: "Expen.TileInfo",
  async beforeRegisterNodeDef(nodeType, nodeData) {
    if (nodeData.name !== "Expen_TileInfo") return;

    const onCreated = nodeType.prototype.onNodeCreated;
    nodeType.prototype.onNodeCreated = function () {
      onCreated?.apply(this, arguments);

      const el = document.createElement("div");
      el.style.cssText =
        "box-sizing:border-box;width:100%;height:100%;padding:6px 10px;" +
        "color:#ddd;font-family:sans-serif;pointer-events:none;" +
        "white-space:nowrap;overflow:hidden;" +
        "display:flex;flex-direction:column;justify-content:center;";
      this.tileInfoEl = el;
      this.tileText = null;
      this.execOff = false;
      this.modeOff = null;

      this.addDOMWidget("tile_info_text", "tile_info", el, {
        serialize: false,
        getMinHeight: () => 60,
      });
      this.setSize([Math.max(this.size[0], 360), 230]);
      this.computeSize = () => [220, 140];

      const node = this;
      new ResizeObserver(() => node.fitTileText()).observe(el);
    };

    nodeType.prototype.fitTileText = function () {
      const el = this.tileInfoEl;
      if (!el) return;
      const rows = Array.from(el.children);
      if (!rows.length) return;
      const maxLen = Math.max(...rows.map((r) => r.textContent.length), 1);
      const w = el.clientWidth - 20;
      const h = el.clientHeight - 12;
      if (w <= 0 || h <= 0) return;
      const size = Math.max(9, Math.min(48, w / (maxLen * 0.6), h / (rows.length * 1.55)));
      el.style.fontSize = size + "px";
      el.style.lineHeight = "1.55";
    };

    nodeType.prototype.renderTileInfo = function () {
      const el = this.tileInfoEl;
      if (!el) return;

      if (this.modeOff || this.execOff) {
        const row = document.createElement("div");
        row.textContent = "Upscaler OFF";
        row.style.cssText = "color:#FF5555;font-weight:bold;text-align:center;";
        el.replaceChildren(row);
      } else if (this.tileText) {
        const rows = String(this.tileText)
          .split("\n")
          .filter((l) => l.trim())
          .map((l) => {
            const idx = l.lastIndexOf(" = ");
            const cut = idx >= 0 ? idx + 3 : l.lastIndexOf(" ") + 1;
            const row = document.createElement("div");
            row.append(l.slice(0, cut));
            const b = document.createElement("span");
            b.textContent = l.slice(cut);
            b.style.cssText = "color:#FFD500;font-weight:bold;";
            row.append(b);
            return row;
          });
        el.replaceChildren(...rows);
      } else {
        el.replaceChildren();
      }
      this.fitTileText();
    };

    const onExecuted = nodeType.prototype.onExecuted;
    nodeType.prototype.onExecuted = function (message) {
      onExecuted?.apply(this, arguments);
      const t = message?.tile_info_text?.[0];
      if (!t) return;
      if (t === "__OFF__") {
        this.execOff = true;
      } else {
        this.execOff = false;
        this.tileText = t;
      }
      this.renderTileInfo();
    };

    const onDraw = nodeType.prototype.onDrawForeground;
    nodeType.prototype.onDrawForeground = function () {
      onDraw?.apply(this, arguments);
      const up = this.getInputNode?.(0);
      const off = isOffMode(this.mode) || !up || isOffMode(up.mode);
      if (off !== this.modeOff) {
        this.modeOff = off;
        this.renderTileInfo();
      }
    };
  },
});