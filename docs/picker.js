"use strict";

// Native selects remain the source of truth, including options rebuilt by the race.
(() => {
  const node = (tag, style) => {
    const el = document.createElement(tag);
    el.className = style;
    return el;
  };
  let current;
  function close(restore) {
    if (!current) return;
    const {button, panel, input} = current;
    current = null;
    panel.hidden = true;
    button.setAttribute("aria-expanded", "false");
    input.setAttribute("aria-expanded", "false");
    if (restore) button.focus({preventScroll: true});
  }

  function position() {
    if (!current) return;
    const {button, panel} = current;
    const rect = button.getBoundingClientRect();
    const viewport = window.visualViewport;
    const above = rect.top - (viewport?.offsetTop || 0);
    const below = (viewport?.height || innerHeight) - above - rect.height;
    const up = below < 310 && above > below;
    panel.classList.toggle("above", up);
    panel.style.maxHeight = Math.max(125, Math.min(354, (up ? above : below) - 16)) + "px";
  }

  function enhance(select) {
    const label = select.labels[0];
    if (!label) return; // Keep aria-labelled selects native.
    const hasIcons = select.hasAttribute("data-language-picker") || ["peer", "cpu-peer", "point"].includes(select.id);
    const root = node("div", "picker");
    const button = node("button", "pick-button");
    const value = node("span", "pick-text");
    const panel = node("div", "pick-panel");
    const input = node("input", "pick-search");
    const list = node("div", "pick-options");
    const empty = node("div", "pick-empty");
    const id = select.id + "-pick";
    button.type = "button";
    button.id = id;
    label.htmlFor = id;
    label.id ||= id + "-label";
    value.id = id + "-text";
    list.id = id + "-list";
    button.setAttribute("aria-labelledby", label.id + " " + value.id);
    button.setAttribute("aria-haspopup", "listbox");
    button.setAttribute("aria-expanded", "false");
    button.setAttribute("aria-controls", list.id);
    input.type = "search";
    input.autocomplete = "off";
    input.spellcheck = false;
    input.placeholder = hasIcons ? "Search languages" : "Search options";
    input.setAttribute("role", "combobox");
    input.setAttribute("aria-autocomplete", "list");
    input.setAttribute("aria-controls", list.id);
    input.setAttribute("aria-label", "Search " + label.textContent.trim());
    list.setAttribute("role", "listbox");
    list.setAttribute("aria-labelledby", label.id);
    empty.setAttribute("role", "status");
    empty.textContent = "No matches";
    let matches = [];
    let active = -1;
    function fill(el, option) {
      if (option && hasIcons) languages.label(el, option.value, option.text);
      else el.textContent = option?.text || "";
    }
    function sync() {
      fill(value, select.selectedOptions[0]);
      button.disabled = select.disabled || !select.length;
      if (!panel.hidden) filter();
    }
    function highlight(index) {
      matches[active]?.classList.remove("active");
      active = index;
      const option = matches[index];
      if (!option) return input.removeAttribute("aria-activedescendant");
      input.setAttribute("aria-activedescendant", option.id);
      option.classList.add("active");
      const top = option.offsetTop - list.offsetTop;
      if (top < list.scrollTop) list.scrollTop = top;
      if (top + option.offsetHeight > list.scrollTop + list.clientHeight)
        list.scrollTop = top + option.offsetHeight - list.clientHeight;
    }
    function choose(index) {
      if (!matches[index]) return;
      const key = matches[index].dataset.value;
      close(true);
      if (key === select.value) return;
      select.value = key;
      select.dispatchEvent(new Event("change", {bubbles: true}));
    }
    function filter() {
      const words = input.value.toLowerCase().trim().split(/\s+/);
      list.replaceChildren();
      matches = [];
      let lastGroup;
      let selected = 0;
      for (const option of select.options) {
        const group = option.parentElement.label || "";
        const alias = !hasIcons ? "" : option.value === "C++" ? "cpp c plus plus" : languages.language(option.value);
        const text = [option.text, option.value, group, alias].join(" ").toLowerCase();
        if (option.disabled || !words.every(word => text.includes(word))) continue;
        if (group && group !== lastGroup) {
          const heading = node("div", "pick-group");
          heading.textContent = group;
          heading.setAttribute("role", "presentation");
          list.append(heading);
        }
        lastGroup = group;
        const item = node("div", "pick-option");
        const index = matches.length;
        item.id = id + "-" + option.index;
        item.dataset.value = option.value;
        item.setAttribute("role", "option");
        item.setAttribute("aria-selected", option.selected);
        if (group) item.setAttribute("aria-label", group + ", " + option.text);
        if (option.selected && !input.value) selected = index;
        fill(item, option);
        item.onclick = () => choose(index);
        list.append(item);
        matches.push(item);
      }
      empty.hidden = matches.length > 0;
      list.scrollTop = 0;
      highlight(selected);
    }
    function open(query = "") {
      close(false);
      current = {root, button, panel, input};
      input.value = query;
      panel.hidden = false;
      button.setAttribute("aria-expanded", "true");
      input.setAttribute("aria-expanded", "true");
      position();
      filter();
      input.focus({preventScroll: true});
    }
    button.onclick = () => panel.hidden ? open() : close(true);
    button.onkeydown = event => {
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        event.preventDefault();
        open();
      } else if (event.key.length === 1 && event.key !== " " && !event.ctrlKey && !event.altKey && !event.metaKey) {
        event.preventDefault();
        open(event.key);
      }
    };
    input.oninput = filter;
    input.onkeydown = event => {
      if (event.isComposing) return;
      if (event.key === "Escape") close(true);
      else if (event.key === "Enter") choose(active);
      else if (["ArrowDown", "ArrowUp"].includes(event.key) && matches.length)
        highlight((active + (event.key === "ArrowUp" ? -1 : 1) + matches.length) % matches.length);
      else return;
      event.preventDefault();
    };
    list.onmousedown = event => event.preventDefault();
    panel.hidden = select.hidden = true;
    select.after(root);
    button.append(value);
    panel.append(input, list, empty);
    root.append(button, panel);
    select.addEventListener("change", sync);
    select.addEventListener("picker-sync", sync);
    new MutationObserver(sync).observe(select, {childList: true, subtree: true, attributes: true});
    sync();
  }

  for (const select of document.querySelectorAll("#benchmarks .selectbox select, select[data-language-picker]")) enhance(select);
  function outside(event) {
    if (current && !current.root.contains(event.target)) close(false);
  }
  document.addEventListener("pointerdown", outside);
  document.addEventListener("focusin", outside);
  window.addEventListener("resize", position);
  window.visualViewport?.addEventListener("resize", position);
})();
