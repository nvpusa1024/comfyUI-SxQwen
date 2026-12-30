// comfyUI-SxQwen · SxQwkuaibo 自建下拉弹层 v3
// 点击值区域 → 弹出自带"Filter list 搜索框 + 词条列表"的弹层，
// 打开瞬间自动滚动定位到当前选中的词条并高亮——定位逻辑完全在本文件内，必然生效。
// 搜索框支持关键字过滤；Esc / 点击外部关闭；回车选中第一个可见项。
// Python 端仍为标准 COMBO；若本扩展加载失败，自动退回原生下拉框。

import { app } from "../../scripts/app.js";

const NODE_NAME = "SxQwkuaibo";
const UPGRADE_DELAY = 150; // 等节点与工作流初始化完成后再替换

let styleReady = false;
let openPopup = null; // { el, anchor, close }

function safeAssign(obj, key, val) {
  try {
    obj[key] = val;
    return true;
  } catch (err) {
    return false;
  }
}

function ensureStyle() {
  if (styleReady) return;
  styleReady = true;
  const style = document.createElement("style");
  style.id = "sxqwen-combo-style";
  style.textContent = `
.sxqwen-row2{display:flex;align-items:center;gap:8px;width:100%;height:26px;padding:2px 6px;box-sizing:border-box;font:600 12px/1.2 -apple-system,'Segoe UI','Microsoft YaHei',sans-serif;color:#dfe3ea;}
.sxqwen-label2{flex:0 0 auto;color:#98a2b3;font-weight:600;}
.sxqwen-value2{flex:1 1 auto;min-width:0;text-align:center;color:#f4f6fa;background:#22262e;border:1px solid #343b47;border-radius:6px;padding:3px 8px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;cursor:pointer;user-select:none;}
.sxqwen-value2:hover{border-color:#4a5468;background:#272c35;}
.sxqwen-popup{position:fixed;z-index:99999;background:#1e222a;border:1px solid #3a4150;border-radius:8px;box-shadow:0 8px 28px rgba(0,0,0,.55);padding:6px;box-sizing:border-box;font:12px/1.4 -apple-system,'Segoe UI','Microsoft YaHei',sans-serif;}
.sxqwen-search{width:100%;box-sizing:border-box;background:#16181d;border:1px solid #3a4150;border-radius:6px;color:#f4f6fa;padding:6px 8px;font:12px/1.2 inherit;outline:none;margin-bottom:6px;}
.sxqwen-search:focus{border-color:#7aa2ff;}
.sxqwen-list{max-height:280px;overflow-y:auto;overflow-x:hidden;}
.sxqwen-item{padding:6px 10px;border-radius:5px;color:#e6e9ef;cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.sxqwen-item:hover{background:#2c313a;}
.sxqwen-item.sxqwen-current{background:#2a3a5c;outline:1px solid #7aa2ff;color:#fff;}
.sxqwen-empty{padding:10px;color:#7a8494;text-align:center;}
`;
  document.head.appendChild(style);
}

function closePopup() {
  if (openPopup) {
    try {
      openPopup.el.remove();
    } catch (err) { /* ignore */ }
    openPopup = null;
    document.removeEventListener("pointerdown", onDocPointerDown, true);
    document.removeEventListener("keydown", onDocKeyDown, true);
  }
}

function onDocPointerDown(e) {
  if (openPopup && !openPopup.el.contains(e.target) && !openPopup.anchor.contains(e.target)) closePopup();
}

function onDocKeyDown(e) {
  if (e.key === "Escape" && openPopup) {
    e.stopPropagation();
    closePopup();
  }
}

function openListPopup(anchorEl, values, getV, setV) {
  closePopup();

  const rect = anchorEl.getBoundingClientRect();
  const el = document.createElement("div");
  el.className = "sxqwen-popup";
  el.addEventListener("pointerdown", (e) => e.stopPropagation()); // 点弹层内部不关闭

  const input = document.createElement("input");
  input.className = "sxqwen-search";
  input.type = "text";
  input.placeholder = "Filter list（输入关键字筛选）";

  const list = document.createElement("div");
  list.className = "sxqwen-list";
  el.append(input, list);

  const current = getV();
  let currentEl = null;

  const rebuild = (kw) => {
    list.innerHTML = "";
    currentEl = null;
    const k = (kw || "").trim().toLowerCase();
    let shown = 0;
    for (const v of values) {
      if (k && !v.toLowerCase().includes(k)) continue;
      const item = document.createElement("div");
      item.className = "sxqwen-item" + (v === current ? " sxqwen-current" : "");
      item.textContent = v;
      item.title = v;
      item.addEventListener("click", () => {
        setV(v);
        closePopup();
      });
      list.appendChild(item);
      if (v === current) currentEl = item;
      shown++;
    }
    if (!shown) {
      const empty = document.createElement("div");
      empty.className = "sxqwen-empty";
      empty.textContent = "（无匹配词条）";
      list.appendChild(empty);
    }
    // ★ 核心：打开瞬间自动滚动定位到上次选择的词条
    requestAnimationFrame(() => {
      if (currentEl) {
        try {
          currentEl.scrollIntoView({ block: "center" });
        } catch (err) {
          try { currentEl.scrollIntoView(); } catch (err2) { /* ignore */ }
        }
      }
    });
  };

  rebuild("");
  input.addEventListener("input", () => rebuild(input.value));
  input.addEventListener("keydown", (e) => {
    e.stopPropagation(); // 防止触发 ComfyUI 全局快捷键
    if (e.key === "Enter") {
      const first = list.querySelector(".sxqwen-item");
      if (first) {
        setV(first.textContent);
        closePopup();
      }
      e.preventDefault();
    } else if (e.key === "Escape") {
      closePopup();
      e.preventDefault();
    }
  });

  document.body.appendChild(el);

  // 定位：默认弹在值区域下方，靠近屏幕底部时改到上方
  const width = Math.max(rect.width, 300);
  el.style.width = width + "px";
  const maxListH = Math.min(280, window.innerHeight - 60);
  list.style.maxHeight = maxListH + "px";
  const approxH = Math.min(el.offsetHeight || 320, maxListH + 60);
  let top = rect.bottom + 4;
  if (top + approxH > window.innerHeight - 8) top = Math.max(8, rect.top - approxH - 10);
  el.style.left = Math.max(8, Math.min(rect.left, window.innerWidth - width - 8)) + "px";
  el.style.top = top + "px";

  document.addEventListener("pointerdown", onDocPointerDown, true);
  document.addEventListener("keydown", onDocKeyDown, true);
  openPopup = { el, anchor: anchorEl, close: closePopup };
  setTimeout(() => input.focus(), 0);
}

function replaceComboWithOwnDropdown(node, widget) {
  const values =
    widget.options && Array.isArray(widget.options.values) ? widget.options.values.slice() : [];
  if (!values.length) return false;

  const idx = node.widgets.indexOf(widget);
  if (idx < 0) return false;
  let saved = values.includes(widget.value) ? widget.value : values[0];
  if (saved == null) saved = values[0];

  // 行控件：标签 + 值区域（点击值区域打开弹层）
  const row = document.createElement("div");
  row.className = "sxqwen-row2";
  row.style.height = "26px";
  const label = document.createElement("span");
  label.className = "sxqwen-label2";
  label.textContent = widget.name;
  const val = document.createElement("div");
  val.className = "sxqwen-value2";
  val.textContent = saved;
  val.title = saved;
  row.append(label, val);

  node.widgets.splice(idx, 1);
  try {
    if (widget.element && widget.element.parentElement) {
      widget.element.parentElement.removeChild(widget.element);
    }
  } catch (err) { /* 旧版 canvas 控件没有 element */ }

  const w = node.addDOMWidget(widget.name, "sxqwen_combo", row, { serialize: true });
  const cur = node.widgets.indexOf(w);
  if (cur >= 0 && cur !== idx) {
    node.widgets.splice(cur, 1);
    node.widgets.splice(idx, 0, w);
  }
  try {
    if (w.options && typeof w.options === "object") w.options.values = values;
  } catch (err) { /* ignore */ }

  // 选中值自维护（不劫持属性），轮询同步外部变化
  let v = saved;
  let lastWritten = saved;
  safeAssign(w, "value", v);
  safeAssign(w, "serializeValue", () => v);

  const render = () => {
    const curVal = w.value;
    if (curVal !== lastWritten && values.includes(curVal)) {
      v = curVal;
      lastWritten = curVal;
    }
    if (val.textContent !== v) {
      val.textContent = v;
      val.title = v;
    }
  };
  const write = (next) => {
    v = next;
    lastWritten = next;
    safeAssign(w, "value", next);
    render();
    if (typeof w.callback === "function") {
      try { w.callback(next); } catch (err) { /* ignore */ }
    }
    app.graph.setDirtyCanvas(true, true);
  };
  render();

  val.addEventListener("pointerdown", (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (openPopup && openPopup.anchor === val) {
      closePopup();
      return;
    }
    openListPopup(val, values, () => v, write);
  });

  const timer = setInterval(render, 300);
  const origOnRemoved = node.onRemoved;
  node.onRemoved = function () {
    clearInterval(timer);
    closePopup();
    if (typeof origOnRemoved === "function") origOnRemoved.apply(this, arguments);
  };

  return true;
}

function isComboWidget(w) {
  if (!w) return false;
  if (w.type === "combo") return true;
  return !!(w.element && w.element.tagName === "SELECT");
}

function upgradeNode(node) {
  if (!node || !Array.isArray(node.widgets) || node.__sxqwenDone) return;
  node.__sxqwenDone = true;
  ensureStyle();

  let changed = 0;
  for (const w of node.widgets.slice()) {
    if (!isComboWidget(w)) continue;
    try {
      if (replaceComboWithOwnDropdown(node, w)) changed++;
    } catch (err) {
      console.warn(`[comfyUI-SxQwen] 控件「${w.name}」替换失败，保留原生下拉框：`, err);
    }
  }
  if (changed) {
    console.info(`[comfyUI-SxQwen] 自建下拉弹层已启用（${changed} 个控件，打开自动定位到上次选择）`);
    if (typeof node.onResize === "function") node.onResize(node.size);
    requestAnimationFrame(() => {
      try {
        node.setSize(node.computeSize());
        app.graph.setDirtyCanvas(true, true);
      } catch (err) { /* ignore */ }
    });
  }
}

app.registerExtension({
  name: "SxQwen.OwnDropdown",
  beforeRegisterNodeDef(nodeType, nodeData) {
    if (nodeData.name !== NODE_NAME) return;
    ensureStyle();
    const onNodeCreated = nodeType.prototype.onNodeCreated;
    nodeType.prototype.onNodeCreated = function () {
      const result = onNodeCreated ? onNodeCreated.apply(this, arguments) : undefined;
      const self = this;
      setTimeout(() => {
        try {
          upgradeNode(self);
        } catch (err) {
          console.warn("[comfyUI-SxQwen] 自建下拉弹层初始化失败，回退原生下拉框：", err);
        }
      }, UPGRADE_DELAY);
      return result;
    };
  },
});

console.info("[comfyUI-SxQwen] 自建下拉弹层已加载（点击值区域打开，自动定位到上次选择）");
