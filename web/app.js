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
function render() {
  const r = releases.find((r) => version(r) === el("version").value);
  const [owner, name] = repo(r).split("/");
  text("author", owner + " /");
  text("name", name);
  text("revision", r.recipe);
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
  const project = el("mode").value === "project";
  el("project-help").hidden = !project;
  el("standalone-help").hidden = project;
  const prefix = project
    ? `hunch add ${r.address}`
    : `hunch install ${r.address} ${owner}+${name}+${version(r)}.json`;
  text("command", `${prefix} --commit ${r.commit} --sha256 ${r.artifact}`);
  text("feedback", "");
  text("copy", "Copy command");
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
  const entries = [...groups]
    .map(([name, rs]) => [name, rs.filter(matches)])
    .filter(([, rs]) => rs.length);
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
      ? "No matches. Try another name or author."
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
el("mode").onchange = render;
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
  text(
    "updated",
    "Updated " +
      new Date(data.updated).toISOString().slice(0, 16).replace("T", " ") +
      " UTC",
  );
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
