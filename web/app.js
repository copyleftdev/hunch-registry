const el = (id) => document.getElementById(id);
const text = (id, s) => (el(id).textContent = s);
const node = (tag, s) => {
  const n = document.createElement(tag);
  n.textContent = s;
  return n;
};
const version = (r) => r.address.split("@")[1];
const repo = (r) => r.address.split("@")[0];
let groups = new Map(),
  selected,
  releases = [];
function rules(r) {
  if (!r.policy)
    return ["Preview unavailable. Inspect policy.json at the source commit."];
  const [rows, fallback] = r.policy;
  return [
    ...rows.map(
      ([key, op, value, label]) =>
        `${key} ${{ lt: "<", ge: "≥", eq: "=" }[op]} ${JSON.stringify(value)} → ${label}`,
    ),
    `Otherwise → ${fallback}`,
  ];
}
function compare() {
  const a = releases.find((r) => version(r) === el("version").value),
    b = releases.find((r) => version(r) === el("other").value);
  const box = el("diff");
  box.replaceChildren();
  if (!b) return;
  const pair = (left, right) => {
    const line = node("div", "");
    line.append(node("span", left), node("span", right));
    if (left !== right) line.className = "changed";
    box.append(line);
  };
  pair(version(a), version(b));
  pair(a.recipe, b.recipe);
  if (a.policy && b.policy) {
    const x = rules(a),
      y = rules(b);
    for (let i = 0; i < Math.max(x.length, y.length); i++)
      pair(x[i] ?? "—", y[i] ?? "—");
  } else {
    pair(a.commit.slice(0, 10), b.commit.slice(0, 10));
    box.append(node("p", "Policy comparison needs two reviewed previews."));
  }
}
function renderCommand(r) {
  const [owner, name] = repo(r).split("/");
  const mode = el("mode").value;
  for (const id of ["project", "standalone", "try"])
    el(`${id}-help`).hidden = mode !== id;
  const prefix = {
    project: `hunch add ${r.address}`,
    standalone: `hunch install ${r.address} ${owner}+${name}+${version(r)}.json`,
    try: `hunch try ${r.address}`,
  }[mode];
  text("command", `${prefix} --commit ${r.commit} --sha256 ${r.artifact}`);
  text("feedback", "");
  text("copy", "Copy command");
}
function render() {
  const r = releases.find((r) => version(r) === el("version").value);
  const [owner, name] = repo(r).split("/");
  text("author", owner + " /");
  text("name", name);
  text("revision", r.recipe);
  text("refresh", `hunch search --refresh ${repo(r)} --status`);
  el("source").href = `https://github.com/${repo(r)}/tree/${r.commit}`;
  const list = el("rules");
  list.replaceChildren();
  rules(r).forEach((s, i) => {
    const line = node("div", "");
    line.append(
      node("small", r.policy ? String(i).padStart(2, "0") : "—"),
      node("code", s),
    );
    list.append(line);
  });
  const box = el("discovery");
  const d = r.discovery;
  box.hidden = !d;
  box.replaceChildren();
  const mode = el("mode");
  mode.querySelector('[value="try"]')?.remove();
  if (d) {
    const count = `${d.examples} example${d.examples === 1 ? "" : "s"}`;
    box.append(
      node("p", d.description),
      node("small", [d.category, ...d.keywords, count].join(" · ")),
    );
    if (d.examples > 0) mode.add(new Option("Try examples", "try"));
  }
  mode.onchange = () => renderCommand(r);
  renderCommand(r);
  el("compare").hidden = releases.length < 2;
  el("other").replaceChildren(
    ...releases
      .filter((x) => x !== r)
      .map((x) => new Option(version(x), version(x))),
  );
  compare();
}
function choose(name, match) {
  selected = name;
  releases = groups.get(name);
  el("version").replaceChildren(
    ...releases.map((r) => new Option(version(r), version(r))),
  );
  el("version").value = version(match);
  el("comparison").hidden = true;
  el("compare").setAttribute("aria-expanded", "false");
  for (const btn of el("list").children)
    btn.setAttribute("aria-pressed", String(btn.dataset.name === name));
  render();
}
const stopwords = new Set("a an the for vs against to with and of in".split(" "));
const words = (s) => s.toLowerCase().match(/[a-z0-9]+/g) ?? [];
function search() {
  const q = el("query").value.trim().toLowerCase();
  const exact = /^(?:(.*)@)?v?(\d+\.\d+\.\d+)$/.exec(q);
  function exactRelease(r) {
    return (
      version(r) === `v${exact[2]}` &&
      (!exact[1] || repo(r) === exact[1] || repo(r).split("/")[1] === exact[1])
    );
  }
  function matches(r) {
    if (exact) return exactRelease(r) || r.recipe === q;
    return `${r.address} ${r.recipe}`.includes(q);
  }
  const matchingGroups = (test) =>
    [...groups]
      .map(([name, rs]) => [name, rs.filter(test)])
      .filter(([, rs]) => rs.length);
  let entries = matchingGroups(matches);
  if (!entries.length && !exact && !/[@/]|\d+\.\d+\.\d+/.test(q)) {
    const terms = words(q).filter((word) => !stopwords.has(word));
    if (terms.length)
      entries = matchingGroups((r) => {
        const d = r.discovery;
        if (!d) return false;
        const fields = [
          r.address,
          r.recipe,
          d.description,
          d.category,
          ...d.keywords,
        ];
        const index = new Set(words(fields.join(" ")));
        return terms.every((term) => index.has(term));
      });
  }
  // A recipe revision can look like a package address. Prefer the package for install.
  if (exact?.[1]) {
    for (const [, rs] of entries)
      rs.sort((a, b) => Number(exactRelease(b)) - Number(exactRelease(a)));
  }
  const count = entries.reduce((n, [, rs]) => n + rs.length, 0);
  text(
    "count",
    `${entries.length} playbook${entries.length === 1 ? "" : "s"} · ${count} release${count === 1 ? "" : "s"}`,
  );
  el("detail").hidden = !entries.length;
  el("message").hidden = !!entries.length;
  text(
    "message",
    q
      ? "No matches. Try another task, name or author."
      : "No active playbooks in this snapshot.",
  );
  el("list").replaceChildren();
  for (const [name, rs] of entries) {
    const btn = node("button", "");
    btn.dataset.name = name;
    btn.append(
      node("b", name.split("/")[1]),
      node("span", name.split("/")[0] + " · " + version(rs[0])),
    );
    btn.onclick = () => choose(name, rs[0]);
    el("list").append(btn);
  }
  if (entries.length) {
    const preferred = exact?.[1]
      ? entries.find(([, rs]) => exactRelease(rs[0]))
      : null;
    const [name, matches] =
      preferred ?? entries.find(([n]) => n === selected) ?? entries[0];
    choose(name, matches[0]);
  }
}
el("query").oninput = search;
el("version").onchange = render;
el("other").onchange = compare;
el("compare").onclick = () => {
  const box = el("comparison");
  box.hidden = !box.hidden;
  el("compare").setAttribute("aria-expanded", String(!box.hidden));
};
el("copy").onclick = async () => {
  const cmd = el("command").textContent;
  try {
    await navigator.clipboard.writeText(cmd);
    if (cmd === el("command").textContent) text("copy", "Copied ✓");
  } catch {
    const range = document.createRange();
    range.selectNodeContents(el("command"));
    getSelection().removeAllRanges();
    getSelection().addRange(range);
    text("feedback", "Command selected. Copy it with your browser.");
  }
};
function showSnapshot(updated) {
  const utc = typeof updated === "string" ? updated.replace(/\+00:00$/, "Z") : "";
  const snapshot = Date.parse(utc);
  // Date.parse can silently normalize nonexistent dates or assume local time.
  if (!Number.isFinite(snapshot) || !/^[0-9]{4}-/.test(utc) ||
      utc.startsWith("0000-") || new Date(snapshot).toISOString() !== utc.replace(/Z$/, ".000Z")) {
    text("updated", "Updated unknown · age unknown");
    return;
  }
  const stamp = new Date(snapshot).toISOString().slice(0, 16).replace("T", " ");
  function tick() {
    const minutes = Math.floor((Date.now() - snapshot) / 60000);
    const hours = Math.floor(minutes / 60);
    const days = Math.floor(hours / 24);
    let age = "age unknown";
    if (days > 0) age = `${days}d ${hours % 24}h ago`;
    else if (hours > 0) age = `${hours}h ${minutes % 60}m ago`;
    else if (minutes >= 0) age = `${minutes}m ago`;
    text("updated", `Updated ${stamp} UTC · ${age}`);
  }
  tick();
  setInterval(tick, 60000);
}
async function load() {
  const res = await fetch("catalog.json", { cache: "no-cache" });
  if (!res.ok) throw Error();
  const data = await res.json();
  for (const r of data.releases) {
    if (
      !/^[a-z0-9][a-z0-9._-]*\/[a-z0-9][a-z0-9._-]*@v[0-9]+\.[0-9]+\.[0-9]+$/.test(
        r.address,
      ) ||
      !/^([a-f0-9]{40})$/.test(r.commit) ||
      !/^([a-f0-9]{64})$/.test(r.artifact)
    )
      throw Error();
    if (!groups.has(repo(r))) groups.set(repo(r), []);
    groups.get(repo(r)).push(r);
  }
  for (const rs of groups.values())
    rs.sort((a, b) =>
      version(b).localeCompare(version(a), "en", { numeric: true }),
    );
  showSnapshot(data.updated);
  search();
}
load().catch(() => {
  el("query").disabled = true;
  el("detail").hidden = true;
  el("message").hidden = false;
  text("updated", "Catalog unavailable");
  text(
    "message",
    "Could not load this snapshot. Reload or check refresh history.",
  );
});
