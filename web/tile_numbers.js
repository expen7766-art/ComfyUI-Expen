import { app } from "../../scripts/app.js";

// Tile Numbers: жёстко фиксируем диапазон ползунка opacity.
//
// Зачем это здесь, если min/max уже заданы в INPUT_TYPES (python):
//   1. ComfyUI кэширует object_info в браузере — после обновления пака
//      фронтенд может продолжать держать старую схему с min=0.05;
//   2. если в custom_nodes лежат две копии пака, побеждает не та, что вы правили;
//   3. сам LiteGraph иногда сохраняет options виджета при загрузке воркфлоу.
// Правка options на уже созданном виджете обходит всё это.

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

  setup() {
    // маркер в консоли: если этой строки нет — фронтенд не загрузил файл
    console.log("[Expen] tile_numbers.js loaded: opacity range forced to", MIN, "-", MAX);
  },

  beforeRegisterNodeDef(nodeType, nodeData) {
    if (nodeData.name !== "Expen_TileNumbers") return;

    // схема ноды — правим до того, как из неё начнут строиться виджеты
    const required = nodeData.input?.required;
    const optional = nodeData.input?.optional;
    fix(required?.opacity?.[1]);
    fix(optional?.opacity?.[1]);

    // ...и повторно на живом виджете, уже после его создания
    const onCreated = nodeType.prototype.onNodeCreated;
    nodeType.prototype.onNodeCreated = function () {
      onCreated?.apply(this, arguments);
      const w = this.widgets?.find((x) => x.name === "opacity");
      if (!w) return;
      fix(w.options);
      if (w.options.min !== MIN) w.options.min = MIN; // options может быть заморожен
    };

    // загрузка/перезагрузка воркфлоу тоже пересобирает виджеты
    const configure = nodeType.prototype.configure;
    nodeType.prototype.configure = function () {
      const r = configure?.apply(this, arguments);
      const w = this.widgets?.find((x) => x.name === "opacity");
      if (w) fix(w.options);
      return r;
    };
  },
});
