export const ICONS = {
  home: "house", menu: "menu", "collapse-navigation": "panel-left-close",
  "expand-navigation": "panel-left-open", spec: "book-open", plan: "list-tree",
  execution: "play", test: "flask-conical", cases: "list-checks",
  info: "info", logs: "scroll-text", preview: "table-properties",
  overview: "layout-grid", "gantt-chart": "gantt-chart", features: "hash", operators: "sigma",
  profiles: "layers-2", datasets: "table-2",
  dimensions: "axis-3d", resolutions: "scan-square", functions: "square-function",
  signatures: "variable", source: "code-xml",
  "source-origin": "map-pin", "source-package": "package", "source-module": "file-code-2",
  grain: "rows-3", scope: "filter", order: "list-ordered",
  schema: "table-2", assembly: "blocks", key: "key-round", "data-type": "braces",
  input: "arrow-right-to-line", output: "arrow-right-from-line", "engine-bind": "circle-play",
  "return-arrow": "arrow-right", errors: "triangle-alert",
  intermediate: "workflow", dependencies: "git-branch",
  invocations: "square-function", "feature-lineage": "diagram-flow-horizontal", "invocation-lineage": "layout-arrow-right",
  merge: "git-merge", seed: "sprout", expand: "expand", collapse: "combine",
  same: "table-properties", emerge: "square-sparkles", vanish: "minimize",
  unrelated: "shuffle", not_applicable: "circle-help",
  external: "arrow-up-right",
  "data-lineage": "monitor-play", stages: "list-ordered", reset: "scan-search",
  "zoom-in": "zoom-in", "zoom-out": "zoom-out",
  "view-2d": "square", "view-3d": "box",
};

export function dataframeSignature(functionDefinition) {
  if (functionDefinition.returns !== "dataframe" && functionDefinition.returns !== "none") {
    return "?→?";
  }
  const inputs = Object.values(functionDefinition.args || {}).filter(argument =>
    argument.type === "dataframe" || argument.type === "dataframe | null").length;
  const outputs = functionDefinition.returns === "dataframe" ? 1 : 0;
  return `${inputs}→${outputs}`;
}

export function dataframeSignatureLabel(functionDefinition) {
  return dataframeSignature(functionDefinition);
}

export function dataframeSignatureIcon() {
  return "functions";
}

export function dataframeSignatureVisual(signature, iconClass = "dataframe-signature-icon") {
  const [inputs, outputs] = signature.split("→");
  const describeCount = (count, kind) => count === "?"
    ? `an unknown number of dataframe ${kind}s`
    : `${count} dataframe ${kind}${count === "1" ? "" : "s"}`;
  const dataframes = (count, side) => count === "?"
    ? icon("not_applicable", "dataframe-signature-unknown")
    : count === "0" ? icon("vanish", "dataframe-signature-zero")
      : Array.from({ length: Number(count) }, () =>
        icon("datasets", `${iconClass}${side === "output" ? ` ${iconClass}-output` : ""}`)).join("");
  return `<span class="dataframe-signature-visual" role="img"
    aria-label="${escape(`${describeCount(inputs, "input")} and ${describeCount(outputs, "output")}`)}">
    <span class="dataframe-signature-count">${dataframes(inputs, "input")}</span>
    ${icon("return-arrow", "dataframe-signature-arrow")}
    <span class="dataframe-signature-count">${dataframes(outputs, "output")}</span>
  </span>`;
}

export function grainRelationshipIcon(grainRelationships) {
  const relationships = (grainRelationships || []).map(item =>
    typeof item === "string" ? item : item?.relationship);
  for (const relationship of [
    "emerge", "vanish", "collapse", "expand", "same", "unrelated", "not_applicable",
  ]) {
    if (relationships.includes(relationship)) return relationship;
  }
  return "operators";
}

const TYPE_ICONS = {
  float: "hash", integer: "hash", numeric: "hash", string: "case-sensitive",
  datetime: "calendar-clock", date: "calendar", boolean: "toggle-left", object: "braces", array: "brackets",
  table: "table-2",
};
const TABULAR_TYPE_NAMES = new Set([
  "dataframe", "lazyframe", "series", "table", "record", "recordbatch",
]);

function dataTypeBaseName(type) {
  const value = String(type ?? "").trim().toLowerCase();
  const optional = value.match(/^(?:typing\.)?optional\[(.*)\]$/);
  if (optional) return dataTypeBaseName(optional[1]);
  return value.split(/[\[({<]/, 1)[0].trim().split(".").pop();
}

export function escape(value) {
  return String(value ?? "").replace(/[&<>"']/g, character => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[character]);
}

export function formatTimestamp(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  const pad = number => String(number).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} `
    + `${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`;
}

export function dataTypeIconName(type) {
  const value = String(type ?? "").trim().toLowerCase();
  const unionMembers = value.split("|").map(member => member.trim());
  if (unionMembers.length > 1) {
    const dataMembers = unionMembers.filter(
      member => !["none", "nonetype", "null"].includes(member),
    );
    if (!dataMembers.length) return null;
    if (dataMembers.every(member => TABULAR_TYPE_NAMES.has(dataTypeBaseName(member)))) {
      return TYPE_ICONS.table;
    }
  }
  const base = dataTypeBaseName(value);
  if (!base || ["unannotated", "unspecified", "unknown", "n/a", "none", "—"].includes(base)) return null;

  if (/^(?:u?int|integer|byte|short|long)\d*$/.test(base)) return TYPE_ICONS.integer;
  if (/^(?:float|double|decimal|numeric|number|real)\d*$/.test(base)) return TYPE_ICONS.float;
  if (/^(?:str|string|text|categorical|category|enum|char|varchar)$/.test(base)) return TYPE_ICONS.string;
  if (/^(?:bool|boolean)$/.test(base)) return TYPE_ICONS.boolean;
  if (/^(?:datetime|timestamp|duration|time)\d*$/.test(base)) return TYPE_ICONS.datetime;
  if (/^date\d*$/.test(base)) return TYPE_ICONS.date;
  if (/^(?:array|list|sequence|tuple|set|iterable)$/.test(base)) return TYPE_ICONS.array;
  if (/^(?:object|dict|map|struct|json)$/.test(base)) return TYPE_ICONS.object;
  if (TABULAR_TYPE_NAMES.has(base)) return TYPE_ICONS.table;
  return "braces";
}

export function dataTypeIcon(type, className) {
  const lucideIcon = dataTypeIconName(type);
  return lucideIcon
    ? `<i data-lucide="${lucideIcon}" class="${className}" data-type="${escape(type)}" aria-hidden="true"></i>`
    : "";
}

export function dataTypeLabel(type, className = "") {
  const value = type || "unspecified";
  return `<span class="data-type-label${className ? ` ${className}` : ""}">
    ${dataTypeIcon(value, "data-type-label-icon")}<span class="data-type-label-text">${escape(value)}</span>
  </span>`;
}

export function typedName(name, type) {
  const value = type || "unspecified";
  return `<span class="typed-name" title="${escape(value)}" aria-label="${escape(`${name} (${value})`)}">${dataTypeIcon(value, "data-type-label-icon") || icon("data-type", "data-type-label-icon")}<span>${escape(name)}</span></span>`;
}

export function display(value) {
  return escape(value == null ? "—" : typeof value === "object" ? JSON.stringify(value) : value);
}

export function icon(key, className = "nav-icon") {
  return `<i class="site-icon icon--${escape(key)} ${className}" data-lucide="${ICONS[key] || "braces"}" aria-hidden="true"></i>`;
}

export function href(view, target = "") {
  return `?view=${encodeURIComponent(view)}${target ? `#${encodeURIComponent(target)}` : ""}`;
}

export function heading(title, description = null, key = title.toLowerCase(), count = null) {
  return `<header class="mb-2 border-b border-slate-800 pb-6">
    <div class="flex flex-wrap items-center gap-3">
      <h1 class="title-with-icon font-display text-3xl font-semibold tracking-tight text-white">${icon(key, "title-icon")}<span>${escape(title)}</span></h1>
      ${count === null ? "" : `<span data-section-count class="ui-badge">${escape(count)} ${escape(title.toLowerCase())}</span>`}
    </div>
    ${description === null ? "" : `<p data-section-description class="mt-3 max-w-3xl text-sm leading-6 text-slate-400"${description ? "" : " hidden"}>${escape(description)}</p>`}
  </header>`;
}

export function badge(label, tone = "neutral") {
  return `<span class="ui-badge ui-badge--${escape(tone)}">${escape(label)}</span>`;
}

export function statistic(label, value) {
  return `<div class="ui-panel" data-stat="${escape(label)}">
    <span class="text-xs text-slate-400">${escape(label)}</span>
    <p class="mt-4 font-display text-3xl font-semibold text-white" data-value="${escape(value ?? 0)}">${escape(value ?? 0)}</p>
  </div>`;
}

export function distribution(title, counts, {
  total = null, note = null, typeLabels = false, iconLabels = false, dimensionLabels = false,
  returnTypeLabels = false, dataframeSignatureLabels = false, tooltip = null, labelFormatter = label => label,
} = {}) {
  const maximum = Math.max(0, ...counts.map(([, value]) => Number(value)));
  return `<section class="ui-panel ui-chart">
    <div class="ui-panel-heading"><div class="ui-chart-title"><h3>${escape(title)}</h3>
      ${tooltip ? `<span class="ui-chart-tooltip" tabindex="0" data-tooltip="${escape(tooltip)}" aria-label="${escape(tooltip)}">${icon("info", "ui-chart-tooltip-icon")}</span>` : ""}
      </div>
      ${total === null ? "" : `<span class="ui-panel-meta">total ${escape(total)}</span>`}</div>
    ${note ? `<p class="ui-panel-description">${escape(note)}</p>` : ""}
    <div class="space-y-4">${counts.map(([label, value, target]) => {
      const tag = target ? "a" : "div";
      return `<${tag}${target ? ` href="${escape(target)}"` : ""} class="ui-chart-row" data-category="${escape(label)}" data-count="${escape(value)}">
        <span class="${iconLabels || dimensionLabels || returnTypeLabels || dataframeSignatureLabels ? "inline-flex items-center gap-2 break-words text-slate-400" : "break-words text-slate-400"}">${dataframeSignatureLabels ? dataframeSignatureVisual(label) : dimensionLabels ? icon("dimensions", "h-4 w-4 shrink-0") : iconLabels ? icon(label, "h-4 w-4 shrink-0") : returnTypeLabels ? icon("return-arrow", "h-4 w-4 shrink-0") : ""}${dataframeSignatureLabels ? "" : returnTypeLabels ? `<span class="data-type-label-text">${escape(label)}</span>` : typeLabels ? dataTypeLabel(label) : escape(labelFormatter(label))}</span>
        <div class="h-3 overflow-hidden rounded-full bg-slate-800" aria-hidden="true"><div class="h-full rounded-full ${label === "merge" ? "bg-amber-400" : "bg-cyan-400"}" style="width:${maximum ? Number(value) / maximum * 100 : 0}%"></div></div>
        <span class="text-right font-mono text-xs text-white">${escape(value)}</span>
      </${tag}>`;
    }).join("") || '<p class="text-sm text-slate-400">No categories to display.</p>'}</div>
  </section>`;
}

export function page(content) {
  return `<div class="model-grid pointer-events-none fixed inset-0 -z-0 opacity-30"></div>
    <div class="relative z-10 mx-auto max-w-7xl px-5 py-8 sm:px-8 lg:px-10"><main>${content}</main></div>`;
}

export function contextHeader(title, key, id, label = title.toLowerCase()) {
  const tag = ["catalog-context", "preview-context"].includes(id) ? "h2" : "h1";
  return `<div class="context-header">
    <div class="context-heading site-nav-heading">
    <${tag} class="title-with-icon" title="${escape(title)}">${icon(key)}<span>${escape(title)}</span></${tag}>
    <button class="nav-label-toggle context-label-toggle" type="button" aria-label="Collapse ${escape(label)} context"
      aria-pressed="false" aria-controls="${id}" title="Collapse ${escape(label)} context">${icon("collapse-navigation")}${icon("expand-navigation")}</button>
    <button class="ui-button context-sheet-close" type="button" aria-label="Close ${escape(label)} menu">Close</button>
    </div></div>`;
}

export function contextGroup(title, items) {
  return `<div class="context-link-group">
  <p class="context-group-label"><span>${escape(title)}</span><span class="context-link-count">${items.length}</span></p>${items.join("")}</div>`;
}

export function contextLink(target, label, key, count = null, type = null) {
  return `<a href="#${encodeURIComponent(target)}">
    ${type !== null ? `<span class="context-link-icon" title="${escape(type)}">${dataTypeIcon(type, "nav-icon") || icon("data-type", "nav-icon")}</span>`
      : key ? `<span class="context-link-icon">${icon(key)}</span>` : ""}
    <span class="context-link-label">${escape(label)}</span>
    ${type === null ? "" : `<span class="sr-only"> (${escape(type)})</span>`}
    ${count === null ? "" : `<span class="context-link-count">${escape(count)}</span>`}
  </a>`;
}

export function shell(data, view, context, content) {
  const projectName = escape(data.project.name || "Untitled analytics project");
  const graphContext = ["lineage", "plan"].includes(view);
  const infoPageTitles = { build: "Build info", test: "Test info", run: "Run info" };
  const contextTitle = graphContext ? "Open graph legend and node details"
    : view === "animation" ? "Animation steps"
      : infoPageTitles[view] || view[0].toUpperCase() + view.slice(1);
  const projectLink = `<a class="site-product" href="${href("home")}" title="${projectName}" aria-label="${projectName}"${view === "home" ? ' aria-current="page"' : ""}><span>${projectName}</span></a>`;
  const navigationGroups = [
    ["build", "Build", [
      ["build", "Build", "gantt-chart"],
    ]],
    ["spec", "Specification", [
      ["profiles", "Profiles", "profiles"],
      ["features", "Features", "features"], ["signatures", "Signatures", "signatures"],
      ["dimensions", "Dimensions", "dimensions"],
      ["lineage", "Lineage", "feature-lineage"],
    ]],
    ["codebase", "Codebase", [
      ["functions", "Functions", "functions"],
    ]],
    ["plan", "Plan", [
      ["plan", "Plan", "invocation-lineage"], ["stages", "Stages", "stages"],
    ]],
    ["test", "Test", [
      ["test", "Test", "test"], ["cases", "Cases", "cases"],
    ]],
    ["execution", "Execution", [
      ["run", "Run", "execution"], ["logs", "Log", "logs"],
      ["preview", "Preview", "preview"],
      ["animation", "Animation", "data-lineage"],
    ]],
  ];
  return `<header class="site-topbar" aria-label="Project context">
      <button class="mobile-nav-toggle" type="button" aria-label="Open navigation" aria-expanded="false" aria-controls="explorer-navigation">${icon("menu")}</button>${projectLink}
    </header>
    ${context ? `<section class="mobile-context-bar" aria-label="Page controls">
      <button class="mobile-context-toggle ui-button" type="button" aria-expanded="false"${graphContext ? ` aria-label="${contextTitle}"` : ""}>
        ${graphContext ? "" : `<span>${escape(contextTitle)}</span>`}<i data-lucide="chevron-down" aria-hidden="true"></i>
      </button><div class="mobile-primary-controls"></div>
    </section><button class="context-backdrop" type="button" aria-label="Close page controls" tabindex="-1"></button>` : ""}
    <div class="site-menus" id="explorer-menus">
    <nav class="site-nav" id="explorer-navigation" aria-label="Explorer pages">
      <div class="site-nav-context"><div class="site-nav-heading">${projectLink}
        <button class="nav-label-toggle" type="button" aria-label="Hide navigation labels" aria-pressed="false" aria-controls="explorer-navigation" title="Hide navigation labels">${icon("collapse-navigation")}${icon("expand-navigation")}</button>
      </div></div>
      <div class="site-nav-pages">${navigationGroups.map(([key, title, sections]) => `
        <section class="site-nav-group" aria-labelledby="nav-group-${key}">
        <h2 class="site-nav-group-title" id="nav-group-${key}">${title}</h2>
        <div class="site-subnav" role="group" aria-label="${title} sections">${sections.map(([route, label, glyph]) => `
          <a aria-label="${label}" title="${label}" href="${href(route)}"${view === route ? ' aria-current="page"' : ""}>${icon(glyph)}<span>${label}</span></a>`).join("")}</div></section>`).join("")}</div>
      <span id="scope-badge" class="build-badge${data.scope.is_scoped ? " build-badge-partial" : ""}"
        title="Spec: complete model. Plan and execution: ${escape(data.scope.label)}"
        aria-label="Build coverage: ${data.scope.is_scoped ? "Partial" : "Full"} build. Spec: complete model. Plan and execution: ${escape(data.scope.label)}">${data.scope.is_scoped ? "Partial" : "Full"} build</span>
    </nav>
    ${context}</div><div class="site-content" id="content">${content}</div>`;
}
