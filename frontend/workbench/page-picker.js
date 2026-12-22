"use strict";

window.renderPagePicker = function (host, page, totalPages, navigate) {
  const last = Math.max(1, totalPages);
  host.classList.add("page-picker");
  host.replaceChildren();
  function button(label, target, name) {
    const control = document.createElement("button");
    control.type = "button";
    control.textContent = label;
    control.setAttribute("aria-label", name);
    control.disabled = target < 1 || target > last;
    if (label === String(page)) control.setAttribute("aria-current", "page");
    control.onclick = () => { if (target !== page) navigate(target); };
    host.append(control);
  }
  button("‹", page - 1, "上一页");
  const numbers = new Set([1, last, page - 1, page, page + 1]);
  if (page <= 2) numbers.add(3);
  if (page >= last - 1) numbers.add(last - 2);
  let previous = 0;
  for (const n of Array.from(numbers).filter(n => n >= 1 && n <= last).sort((a, b) => a - b)) {
    if (n - previous === 2) button(String(n - 1), n - 1, "第 " + (n - 1) + " 页");
    if (n - previous > 2) host.append("…");
    button(String(n), n, "第 " + n + " 页");
    previous = n;
  }
  button("›", page + 1, "下一页");
  const form = document.createElement("form");
  const label = document.createElement("label");
  label.textContent = "Go to: ";
  const input = document.createElement("input");
  Object.assign(input, {type:"number", min:"1", max:String(last), required:true, placeholder:"页码"});
  input.setAttribute("aria-label", "跳转页码，按回车确认");
  form.onsubmit = event => {
    event.preventDefault();
    if (form.reportValidity() && input.valueAsNumber !== page) navigate(input.valueAsNumber);
  };
  label.append(input);
  form.append(label);
  host.append(form);
};
