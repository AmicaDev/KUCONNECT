// Small dependency-free SVG charts. Each chart is an image with a text summary and a hidden data table.
const NS = "http://www.w3.org/2000/svg";
const svgEl = (tag, attrs = {}) => { const n = document.createElementNS(NS, tag); Object.entries(attrs).forEach(([k, v]) => n.setAttribute(k, v)); return n; };
const html = (tag, className, text) => { const n = document.createElement(tag); if (className) n.className = className; if (text !== undefined) n.textContent = text; return n; };

function table(rows, headers) {
  const t = html("table", "visually-hidden");
  const head = html("tr"); headers.forEach((h) => head.append(html("th", "", h))); t.append(head);
  rows.forEach((r) => { const tr = html("tr"); r.forEach((c) => tr.append(html("td", "", String(c)))); t.append(tr); });
  return t;
}

// Columns for values over a category axis (hours, days).
export function barChart(container, values, labels, { title }) {
  const W = 320, H = 120, pad = 18, max = Math.max(1, ...values), bw = (W - pad) / values.length;
  const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H + 16}`, class: "chart", role: "img", "aria-label": `${title}. Highest value ${Math.max(...values)}.` });
  svg.append(svgEl("line", { x1: pad, y1: H, x2: W, y2: H, class: "axis" }));
  values.forEach((v, i) => {
    const h = (v / max) * (H - 8);
    svg.append(svgEl("rect", { x: pad + i * bw + 1, y: H - h, width: Math.max(1, bw - 2), height: h, rx: 2, class: "bar" }));
  });
  [0, Math.floor(values.length / 2), values.length - 1].forEach((i) => {
    const t = svgEl("text", { x: pad + i * bw + bw / 2, y: H + 12, "text-anchor": "middle", class: "tick" }); t.textContent = labels[i]; svg.append(t);
  });
  const top = svgEl("text", { x: 0, y: 10, class: "tick" }); top.textContent = max; svg.append(top);
  container.replaceChildren(svg, table(values.map((v, i) => [labels[i], v]), ["Label", "Count"]));
}

export function lineChart(container, points, { title }) {
  const W = 320, H = 120, pad = 22, values = points.map((p) => p.count), max = Math.max(1, ...values);
  const x = (i) => pad + (i * (W - pad - 4)) / Math.max(1, points.length - 1), y = (v) => H - (v / max) * (H - 10);
  const line = values.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join(" ");
  const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H + 16}`, class: "chart", role: "img", "aria-label": `${title}. ${values.reduce((a, b) => a + b, 0)} in total; highest day ${Math.max(...values)}.` });
  svg.append(svgEl("line", { x1: pad, y1: H, x2: W, y2: H, class: "axis" }));
  svg.append(svgEl("path", { d: `${line} L${x(values.length - 1)} ${H} L${x(0)} ${H} Z`, class: "area" }));
  svg.append(svgEl("path", { d: line, class: "line", fill: "none" }));
  [0, points.length - 1].forEach((i) => { const t = svgEl("text", { x: x(i), y: H + 12, "text-anchor": i ? "end" : "start", class: "tick" }); t.textContent = points[i].date.slice(5); svg.append(t); });
  const top = svgEl("text", { x: 0, y: 10, class: "tick" }); top.textContent = max; svg.append(top);
  container.replaceChildren(svg, table(points.map((p) => [p.date, p.count]), ["Date", "Count"]));
}

// Labelled horizontal bars for ranked lists.
export function rankedBars(container, items, { empty = "Nothing to show yet." } = {}) {
  container.replaceChildren();
  if (!items.length) { container.append(html("p", "muted", empty)); return; }
  const max = Math.max(1, ...items.map((i) => i.count));
  const list = html("ul", "ranked");
  items.forEach((item) => {
    const li = html("li");
    const name = html("span", "ranked-label", item.label); name.title = item.label;
    const bar = html("span", "ranked-bar"); const fill = html("span"); fill.style.width = `${Math.max(3, (item.count / max) * 100)}%`; bar.append(fill);
    li.append(name, bar, html("strong", "", String(item.count)));
    list.append(li);
  });
  container.append(list);
}
