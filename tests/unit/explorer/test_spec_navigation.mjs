import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

const root = new URL("../../../src/uptimely/explorer_frontend/static/js/", import.meta.url);
const moduleUrl = source => `data:text/javascript;base64,${Buffer.from(source).toString("base64")}`;
const shared = moduleUrl(await readFile(new URL("rendering/shared_markup.js", root), "utf8"));
const lineageConfig = moduleUrl(await readFile(new URL("lineage/lineage_config.js", root), "utf8"));
const resultComponents = moduleUrl((await readFile(new URL("rendering/result_components.js", root), "utf8"))
  .replace("./shared_markup.js", shared));
const pages = moduleUrl((await readFile(new URL("rendering/page_renderer.js", root), "utf8"))
  .replace("./shared_markup.js", shared)
  .replace("./result_components.js", resultComponents)
  .replace("../lineage/lineage_config.js", lineageConfig));
const catalog = (await readFile(new URL("catalogs/catalog_renderer.js", root), "utf8"))
  .replace("../rendering/shared_markup.js", shared)
  .replace("../rendering/page_renderer.js", pages);
const { catalogContext, renderCatalog, schemaColumns, stageCards, features } = await import(moduleUrl(catalog));
const catalogNavigation = (await readFile(new URL("catalogs/catalog_navigation.js", root), "utf8"))
  .replace("function initializeProfileTabs", "export function initializeProfileTabs");
const { initializeCatalog, initializeProfileTabs } = await import(moduleUrl(catalogNavigation));
const { Router } = await import(moduleUrl(
  await readFile(new URL("application/history_router.js", root), "utf8"),
));
const {
  badge, dataTypeIcon, dataTypeIconName, distribution, grainRelationshipIcon, heading,
  icon, shell, typedName,
  statistic, contextHeader,
} = await import(shared);
const { dashboard, lineage, planInfo } = await import(pages);

test("Build info uses the Gantt chart icon in navigation and has its own page title", () => {
  const markup = shell({ project: {} }, "build", "", "");
  assert.match(markup, /href="\?view=build"[^>]*>[\s\S]*?data-lucide="gantt-chart"[\s\S]*?Build/);
  const content = planInfo({
    plan: {
      plan_version: 1, invocation_count: 0, function_count: 0, profile_count: 0,
      feature_count: 0, stage_count: 1, dependency_count: 0, max_stage_invocations: 0,
      invocation_role_counts: [["compute", 0]],
    },
    build: { built_at: "2026-12-01T10:00:00Z" },
    stages: [{ stage: 1, steps: [] }],
  });
  assert.match(content, /<h1[^>]*>[\s\S]*?data-lucide="info"[\s\S]*?<span>Build info<\/span><\/h1>/);
  assert.match(content, /engine-outcome-summary/);
  assert.match(content, /engine-timing/);
  assert.match(content, /aria-label="Build timing"[\s\S]*?Finished[\s\S]*?2026-12-01 10:00:00/);
  assert.match(content, /class="engine-fields"[\s\S]*?Plan version[\s\S]*?Dependencies/);
  assert.doesNotMatch(content, /ui-chart|Invocations by binding role|Invocations by stage/);
});

test("Lineage uses the horizontal flow diagram icon", () => {
  assert.match(icon("feature-lineage"), /data-lucide="diagram-flow-horizontal"/);
});

test("Topology uses the right arrow layout icon", () => {
  assert.match(icon("invocation-lineage"), /data-lucide="layout-arrow-right"/);
});

test("resolutions use the scan square icon", () => {
  assert.match(icon("resolutions"), /data-lucide="scan-square"/);
});

test("grain relationships map to their relationship icons", () => {
  assert.match(icon("same"), /data-lucide="table-properties"/);
  assert.match(icon("emerge"), /data-lucide="square-sparkles"/);
  assert.match(icon("vanish"), /data-lucide="minimize"/);
  assert.equal(grainRelationshipIcon([{ relationship: "emerge" }]), "emerge");
  assert.equal(grainRelationshipIcon([{ relationship: "vanish" }]), "vanish");
});

test("function usage groups named operators by profile without semantic metadata", () => {
  const fn = { name: "Read", returns: "dataframe" };
  const { content } = renderCatalog({ catalogs: {
    summary: { function_count: 1 },
    configuration: {
      functions: { read: fn },
      profiles: { telemetry: {
        name: "Telemetry", grain: [], features: {},
        operators: {
          load: {
            name: "Load telemetry", compute: { function: "read" },
            merge: { function: "read" },
          },
          refresh: {
            name: "Refresh telemetry", compute: { function: "other" },
            merge: { function: "read" },
          },
        },
      } },
    },
    function_groups: { Uncategorized: { read: fn } },
  } }, "functions");
  const usage = content.match(/<section class="function-usage"[\s\S]*?<\/section>/)[0];
  assert.equal((usage.match(/function-usage-item /g) || []).length, 1);
  assert.match(usage, /href="\?view=profiles#profile-telemetry">Telemetry<\/a>/);
  assert.match(usage, /href="\?view=profiles#operator-telemetry-load">[^]*?Load telemetry<\/a>/);
  assert.match(usage, /href="\?view=profiles#operator-telemetry-refresh">[^]*?Refresh telemetry<\/a>/);
  assert.equal((usage.match(/#operator-telemetry-load/g) || []).length, 1);
  assert.doesNotMatch(usage, /function-usage-role|binding|compute \+ merge|not_applicable/);
});

test("profile overview groups cards by category and collects uncategorized profiles", () => {
  const { content } = renderCatalog({ catalogs: { summary: {}, configuration: {
    dimensions: {}, functions: {}, profiles: {
      first: { name: "First", category: "Batch & <source>", grain: [], features: {}, operators: {} },
      second: { name: "Second", category: "Realtime", grain: [], features: {}, operators: {} },
      third: { name: "Third", category: "Batch & <source>", grain: [], features: {}, operators: {} },
      fourth: { name: "Fourth", grain: [], features: {}, operators: {} },
    },
  } } }, "profiles");
  const overview = content.slice(0, content.indexOf('<div class="space-y-8">'));
  const groups = [...overview.matchAll(
    /<section\s+class="profile-summary-category-group" data-profile-category="([^"]+)">([\s\S]*?)<\/section>/g,
  )];

  assert.deepEqual(groups.map(([, category]) => category), [
    "Batch &amp; &lt;source&gt;", "Realtime", "Uncategorized",
  ]);
  assert.match(groups[0][2], /<h2 class="profile-summary-category-heading">Batch &amp; &lt;source&gt;<\/h2>/);
  assert.deepEqual(
    groups.map(([, , group]) => [...group.matchAll(/href="#profile-([^"]+)"/g)].map(([, id]) => id)),
    [["first", "third"], ["second"], ["fourth"]],
  );
  assert.equal((overview.match(/class="profile-summary-card"/g) || []).length, 4);
});

test("function source and signature share a responsive grid", async () => {
  const css = await readFile(new URL("../css/spec.css", root), "utf8");
  assert.match(css, /\.function-detail\s*\{[^}]*container-type:\s*inline-size/);
  assert.match(css, /\.function-origin-grid\s*\{[^}]*grid-template-columns:\s*repeat\(auto-fit,\s*minmax\(min\(100%,\s*360px\),\s*1fr\)\)/);
  assert.match(css, /\.function-origin-grid\s*\{[^}]*margin-top:\s*0/);
  assert.doesNotMatch(css, /function-kind-graphic/);
  assert.match(css, /\.function-metadata-grid\s*\{[^}]*grid-template-columns:\s*repeat\(auto-fit,\s*minmax\(min\(100%,\s*220px\),\s*1fr\)\)/);
  assert.match(css, /\.function-example\s*\{[^}]*min-width:\s*0/);
  assert.match(css, /\.function-description\s*\{[^}]*border-left:\s*3px solid/);
  assert.doesNotMatch(css.match(/\.function-description\s*\{[^}]*\}/)[0], /max-width/);
  assert.doesNotMatch(css.match(/\.function-description p\s*\{[^}]*\}/)[0], /white-space:\s*pre/);
  assert.match(css, /\.function-description p \+ p\s*\{[^}]*margin-top:\s*12px/);
  assert.match(css, /\.function-metadata-card p,\s*\.function-metadata-card li\s*\{[^}]*margin:\s*0/);
  assert.match(css, /\.function-metadata-card ul\s*\{[^}]*margin:\s*0/);
  assert.match(css, /\.function-error-type\s*\{[^}]*color:\s*#fca5a5/);
});

test("function overview charts use a single full-width column", async () => {
  const css = await readFile(new URL("../css/spec.css", root), "utf8");
  assert.match(css, /\.function-overview-charts\s*\{\s*grid-template-columns:\s*minmax\(0,\s*1fr\)/);
});

test("data type icons normalize common aliases and composed types", () => {
  for (const [type, name] of [
    ["Float64", "hash"], ["uint32", "hash"], ["array[string]", "brackets"],
    ["object{str: float}", "braces"], ["pandas.DataFrame", "table-2"],
    ["polars.LazyFrame", "table-2"], ["pyarrow.Table", "table-2"],
    ["pyarrow.RecordBatch", "table-2"], ["Optional[pyarrow.RecordBatch]", "table-2"],
    ["pyarrow.Table | None", "table-2"], ["dataframe | null", "table-2"],
    ["boolean", "toggle-left"], ["datetime64[ns]", "calendar-clock"],
  ]) {
    assert.equal(dataTypeIconName(type), name, type);
    assert.match(dataTypeIcon(type, "type-icon"), new RegExp(`data-lucide="${name}"`), type);
  }
  assert.equal(dataTypeIconName("unspecified"), null);
  assert.equal(dataTypeIconName("unannotated"), null);
});

test("typed names put the icon before the name without visible type text", () => {
  const markup = typedName("<reading>", "array[string]");
  assert.match(markup, /title="array\[string\]" aria-label="&lt;reading&gt; \(array\[string\]\)"/);
  assert.match(markup, /data-lucide="brackets"[^>]*><\/i><span>&lt;reading&gt;<\/span>/);
  assert.doesNotMatch(markup, />array\[string\]</);
  assert.match(typedName("unknown", null), /data-lucide="braces"/);
});

test("function context uses generic function icons instead of dataframe semantic labels", () => {
  const context = catalogContext({ catalogs: { function_groups: {
    "Data_loading": {
      load: { name: "Load data", returns: "dataframe", args: { dataset: { type: "dataframe" } } },
      fetch: { name: "Fetch data", returns: "dataframe" },
    },
    Uncategorized: { score: { name: "Score", returns: "none", args: { dataset: { type: "dataframe" } } } },
    Empty: {},
  } } }, "functions");
  assert.match(context, /context-group-label"><span>Data Loading<\/span><span class="context-link-count">2<\/span>/);
  assert.match(context, /context-group-label"><span>Uncategorized<\/span><span class="context-link-count">1<\/span>/);
  assert.match(context, /href="#function-load"[\s\S]*?data-lucide="square-function"/);
  assert.match(context, /href="#function-fetch"[\s\S]*?data-lucide="square-function"/);
  assert.match(context, /href="#function-score"[\s\S]*?data-lucide="square-function"/);
  assert.doesNotMatch(context, /Function kind:|context-sublinks|href="#functions-|>Empty<\/span>/);
});

test("produced schema is a table listing declared columns vertically with their metadata", () => {
  const { content } = renderCatalog({
    catalogs: {
      summary: {},
      configuration: { dimensions: {}, functions: {}, profiles: {
        readings: { name: "Readings", grain: [], operators: {}, features: {
          temperature: { name: "Temperature", type: "float", unit: "C" },
          label: { type: "string" },
        } },
      } },
    },
  }, "profiles");
  assert.match(content, /role="tab"[^>]*>Schema<\/button>/);
  assert.doesNotMatch(content, /Produced dataset/);
  const table = content.match(/<table data-dataset-schema="readings"[\s\S]*?<\/table>/)[0];
  assert.equal((table.match(/scope="col"/g) || []).length, 4);
  assert.match(table, /<th scope="col">Role<\/th><th scope="col">Origin<\/th><th scope="col">Unit<\/th>/);
  assert.equal((table.match(/scope="row"/g) || []).length, 2);
  assert.match(table, /data-schema-column="temperature"[\s\S]*?data-lucide="hash"[\s\S]*?<span>temperature<\/span>[\s\S]*?ui-badge--green[\s\S]*?>Feature<\/span>[\s\S]*?profile-schema-origin-source[\s\S]*?>Source<\/span>[\s\S]*?>C<\/td>/);
  assert.doesNotMatch(table, />Data type<|>float<|>string<|data-type-label-text|Temperature/);
  assert.match(table, /<colgroup>/);
  assert.match(table, /data-schema-column="label"[\s\S]*?data-lucide="case-sensitive"[\s\S]*?<span>label<\/span>[\s\S]*?—<\/td>/);
});

test("profile details group grain and scope, schema, and operators into accessible tabs", () => {
  const { content } = renderCatalog({
    catalogs: { summary: {}, configuration: {
      dimensions: {}, functions: { read: { returns: "dataframe" } },
      profiles: { readings: {
        grain: [], scope: "one row per reading", features: { temperature: { type: "float" } },
        operators: { load: {
          role: "assembly",
          compute: { function: "read" }, interface: { inputs: [], outputs: ["$features.temperature"] },
        }, write: {
          role: "publish",
          compute: { function: "read" }, interface: { inputs: [], outputs: [] },
        } },
      } },
    } },
  }, "profiles");
  const profile = content.match(/<article id="profile-readings"[\s\S]*?<\/article>/)[0];
  const tabs = [...profile.matchAll(/<button[^>]*role="tab"[^>]*>([\s\S]*?)<\/button>/g)];
  assert.deepEqual(tabs.map(([, title]) => title), ["Structure", "Schema", "Assembly", "Publish"]);
  assert.match(profile, /role="tablist" aria-label="Profile details"/);
  assert.match(profile, /aria-selected="true" aria-controls="profile-readings-panel-structure" tabindex="0">Structure<\/button>/);
  assert.match(profile, /id="profile-readings-panel-structure"[^>]*data-profile-tab-panel="structure"[^>]*>[\s\S]*?<p class="profile-detail-note" role="note">Grain, row scope, and ordering\.<\/p>[\s\S]*?Grain[\s\S]*?Scope[\s\S]*?one row per reading/);
  assert.match(content, /id="profile-readings-panel-schema"[^>]*data-profile-tab-panel="schema"[^>]*hidden>[\s\S]*?<p class="profile-detail-note" role="note">Assembled dataset columns\.<\/p>[\s\S]*?<table data-dataset-schema="readings"/);
  const assemblyPanel = content.match(
    /<section id="profile-readings-panel-assembly"[\s\S]*?(?=<section id="profile-readings-panel-publish")/,
  )[0];
  const publishPanel = content.slice(content.indexOf('id="profile-readings-panel-publish"'));
  assert.match(assemblyPanel, /<p class="profile-detail-note" role="note">Operators that produce columns in the profile's dataset\.<\/p>/);
  assert.match(assemblyPanel, /data-profile-operator="load"/);
  assert.doesNotMatch(assemblyPanel, /data-profile-operator="write"/);
  assert.match(publishPanel, /<p class="profile-detail-note" role="note">Operators that consume the profile's dataset\.<\/p>/);
  assert.match(publishPanel, /data-profile-operator="write"/);
  assert.doesNotMatch(publishPanel, /data-profile-operator="load"/);
  assert.doesNotMatch(profile, /profile-detail-subheading[^>]*>[^]*?<span>Produced schema<\/span>|profile-detail-subheading[^>]*>[^]*?<span>(Assembly|Publish)<\/span>/);
});

test("profile operators mark only the configured seed operator with a sprout badge", () => {
  const { content } = renderCatalog({
    catalogs: { summary: {}, configuration: {
      dimensions: {}, functions: {
        read: { returns: "dataframe" }, calculate: { returns: "dataframe" },
      },
      profiles: { readings: {
        seed: "load", grain: [], features: {}, operators: {
          load: {
            role: "assembly",
            compute: { function: "read" }, interface: { inputs: [], outputs: [] },
          },
          calculate: {
            role: "assembly",
            compute: { function: "calculate" }, interface: { inputs: [], outputs: [] },
          },
        },
      } },
    } },
  }, "profiles");
  const seedOperator = content.match(/<article id="operator-readings-load"[\s\S]*?<\/article>/)[0];
  const otherOperator = content.match(/<article id="operator-readings-calculate"[\s\S]*?<\/article>/)[0];
  assert.match(seedOperator, /class="ui-badge ui-badge--neutral profile-operator-seed-badge"><i class="site-icon icon--seed profile-operator-seed-badge-icon" data-lucide="sprout" aria-hidden="true"><\/i>Seed<\/span>/);
  assert.doesNotMatch(otherOperator, /profile-operator-seed-badge/);
  assert.equal((content.match(/class="ui-badge ui-badge--neutral profile-operator-seed-badge"/g) || []).length, 1);
});

test("profile tabs respond to click and keyboard navigation and deep links", t => {
  const names = ["structure", "schema", "assembly", "publish"];
  const panels = new Map(names.map(name => [`panel-${name}`, {
    id: `panel-${name}`, hidden: name !== "structure",
    closest: selector => selector === "[data-profile-tabs]" ? root : null,
  }]));
  const attributes = new Map();
  const tabs = names.map(name => ({
    attributes: new Map([["aria-controls", `panel-${name}`], ["aria-selected", String(name === "structure")]]),
    tabIndex: name === "structure" ? 0 : -1,
    closest(selector) {
      if (selector === '[role="tab"]') return this;
      if (selector === '[role="tablist"]') return tablist;
      return null;
    },
    getAttribute(key) { return this.attributes.get(key); },
    setAttribute(key, value) { this.attributes.set(key, value); },
    focus() { this.focused = true; },
  }));
  const handlers = {};
  const tablist = {
    querySelectorAll: selector => selector === '[role="tab"]' ? tabs : [],
    addEventListener: (type, handler) => { handlers[type] = handler; },
    contains: tab => tabs.includes(tab),
  };
  const root = { querySelector: selector => selector === '[role="tablist"]' ? tablist : null };
  const document = {
    querySelectorAll: selector => selector === "[data-profile-tabs]" ? [tablist] : [],
    getElementById: id => panels.get(id),
  };
  const descriptor = Object.getOwnPropertyDescriptor(globalThis, "document");
  Object.defineProperty(globalThis, "document", { configurable: true, value: document });
  t.after(() => {
    if (descriptor) Object.defineProperty(globalThis, "document", descriptor);
    else delete globalThis.document;
  });

  const activateTabForTarget = initializeProfileTabs(new AbortController().signal);
  handlers.click({ target: tabs[1] });
  assert.deepEqual(tabs.map(tab => tab.getAttribute("aria-selected")), ["false", "true", "false", "false"]);
  assert.deepEqual(names.map(name => panels.get(`panel-${name}`).hidden), [true, false, true, true]);
  handlers.keydown({ target: tabs[1], key: "ArrowRight", preventDefault() {} });
  assert.equal(tabs[2].getAttribute("aria-selected"), "true");
  assert.equal(tabs[2].focused, true);
  activateTabForTarget({ closest: () => panels.get("panel-publish") });
  assert.equal(tabs[3].getAttribute("aria-selected"), "true");
  assert.deepEqual(names.map(name => panels.get(`panel-${name}`).hidden), [true, true, true, false]);
});

test("schema columns distinguish feature roles and origins", () => {
  const config = {
    dimensions: { machine: { resolutions: { unit: { key: "machine_id" } } } },
    functions: { read: { returns: "dataframe" }, compute: { returns: "dataframe" } },
  };
  const profile = {
    grain: [{ dimension: "machine", resolution: "unit" }],
    features: { machine_id: {}, temperature: {}, score: {}, orphan: {}, imported: {} },
    operators: {
      load: { produces_target_features: false, compute: { function: "read" }, interface: { outputs: ["$features.machine_id", "$features.temperature"] } },
      calculate: { produces_target_features: true, compute: { function: "compute" }, interface: { outputs: ["$features.score", "$features.score"] } },
      revise: { produces_target_features: true, compute: { function: "compute" }, interface: { outputs: ["$features.score"] } },
      import: { execution_form: "compute + merge", produces_target_features: false, compute: { function: "compute" }, interface: { outputs: ["$features.imported"] } },
    },
  };
  config.profiles = { telemetry: profile };
  const columns = schemaColumns(config, profile);
  assert.deepEqual(columns.map(({ id, role, origin }) => [id, role, origin]), [
    ["machine_id", "ID", "Source"], ["temperature", "Feature", "Source"],
    ["score", "Feature", "Calculated"], ["orphan", "Feature", "Source"],
    ["imported", "Feature", "Imported"],
  ]);
  const { content } = renderCatalog({ catalogs: { summary: {}, configuration: config } }, "profiles");
  const table = content.match(/<table data-dataset-schema="telemetry"[\s\S]*?<\/table>/)[0];
  for (const [id, origin] of [
    ["temperature", "Source"], ["score", "Calculated"], ["imported", "Imported"],
  ]) {
    assert.match(table, new RegExp(`data-schema-column="${id}"[\\s\\S]*?ui-badge--green[\\s\\S]*?>Feature</span>[\\s\\S]*?profile-schema-origin-${origin.toLowerCase()}[\\s\\S]*?>${origin}</span>`));
  }
  assert.doesNotMatch(table, /profile-schema-badge-icon/);
});

test("grain keys and relations have distinct schema roles and use resolution types", () => {
  const config = {
    dimensions: { time: { resolutions: {
      timestamp: { key: "timestamp", type: "datetime" },
      hour: { key: "hour", type: "datetime" },
    } } },
    functions: { read: { returns: "dataframe" } },
    profiles: { telemetry: {
      grain: [{ dimension: "time", resolution: "timestamp" }],
      relations: [{ dimension: "time", resolution: "hour" }],
      features: { pressure: { type: "float" } },
      operators: { read: {
        compute: { function: "read", args: {} },
        interface: { outputs: ["$features.timestamp", "$features.hour", "$features.pressure"] },
      } },
    } },
  };
  assert.deepEqual(features(config).map(item => item.featureId), ["pressure"]);
  const columns = schemaColumns(config, config.profiles.telemetry);
  assert.deepEqual(columns.map(({ id, type, role }) => ({ id, type, role })), [
    { id: "timestamp", type: "datetime", role: "ID" },
    { id: "hour", type: "datetime", role: "Relation" },
    { id: "pressure", type: "float", role: "Feature" },
  ]);
  assert.deepEqual(columns.map(({ id, origin }) => [id, origin]), [
    ["timestamp", "Source"], ["hour", "Source"], ["pressure", "Source"],
  ]);
  const { content } = renderCatalog({
    catalogs: { summary: {}, configuration: config },
  }, "profiles");
  const table = content.match(/<table data-dataset-schema="telemetry"[\s\S]*?<\/table>/)[0];
  assert.match(table, /data-schema-column="timestamp"[\s\S]*?ui-badge--blue[\s\S]*?>ID<\/span>[\s\S]*?profile-schema-origin-source[\s\S]*?>Source<\/span>/);
  assert.match(table, /data-schema-column="hour"[\s\S]*?ui-badge--neutral[\s\S]*?>Relation<\/span>[\s\S]*?profile-schema-origin-source[\s\S]*?>Source<\/span>/);
  assert.match(table, /data-schema-column="pressure"[\s\S]*?ui-badge--green[\s\S]*?>Feature<\/span>[\s\S]*?profile-schema-origin-source[\s\S]*?>Source<\/span>/);
  assert.doesNotMatch(table, />Dimension<\/span>/);
});

test("profile assembly and publish tabs show only their respective operators", () => {
  const operators = [
    ["load", "assembly"], ["calculate", "assembly"], ["expand", "assembly"],
    ["derive", "assembly"], ["aggregate", "assembly"], ["notify", "publish"],
    ["publish", "publish"],
  ];
  const operatorDeclarations = Object.fromEntries(operators.map(([operator, role], index) => [`operator_${index}`, {
    role,
    execution_form: operator === "aggregate" ? "compute + merge" : "compute",
    binding_roles: operator === "aggregate" ? ["compute", "merge"] : ["compute"],
    grain_relationships: [],
    compute: { function: operator, args: { output: `$outputs.value_${index}` } },
    interface: { inputs: [], outputs: [] },
  }]));
  const configuration = {
    dimensions: {},
    functions: Object.fromEntries(operators.map(([operator]) => [operator, {
      name: `${operator} function`, returns: operator === "notify" ? "none" : "dataframe",
    }])),
    profiles: { telemetry: { grain: [], features: {}, operators: operatorDeclarations } },
  };
  const stages = [{ steps: Object.keys(operatorDeclarations).map((operator_id, index) => ({
    profile: "telemetry", operator_id, role: "compute",
    args: { output: { type: { function: "string" }, value: `resolved_${index}` } },
  })) }];
  const render = () => renderCatalog({ catalogs: { summary: {}, configuration }, stages }, "profiles").content;
  const content = render();
  const assemblyPanel = content.match(/id="profile-telemetry-panel-assembly"[^]*?<\/section>/)[0];
  const publishPanel = content.match(/id="profile-telemetry-panel-publish"[^]*?<\/section>/)[0];
  assert.deepEqual(
    [...assemblyPanel.matchAll(/data-profile-operator="([^"]+)"/g)].map(match => match[1]),
    ["operator_0", "operator_1", "operator_2", "operator_3", "operator_4"],
  );
  assert.deepEqual(
    [...publishPanel.matchAll(/data-profile-operator="([^"]+)"/g)].map(match => match[1]),
    ["operator_5", "operator_6"],
  );
  assert.equal((content.match(/data-execution-form="compute"/g) || []).length, operators.length - 1);
  assert.equal((content.match(/data-execution-form="compute \+ merge"/g) || []).length, 1);
  assert.doesNotMatch(content, /No dataset output/);
  assert.match(content, /<summary>Arguments<\/summary>/);
  assert.match(content, /<span class="ui-badge profile-operator-argument-value"><code class="language-json">\$outputs\.value_1<\/code><\/span>/);
  assert.doesNotMatch(content, /class="language-json">resolved_1<\/code>/);
  assert.match(content, /href="\?view=functions#function-calculate">calculate function/);

  configuration.profiles.telemetry.operators = { calculate: operatorDeclarations.operator_1 };
  const calculatedOnly = render();
  assert.match(calculatedOnly, /role="tab"[^>]*>Assembly<\/button>/);
  assert.match(calculatedOnly, /role="tab"[^>]*>Publish<\/button>/);
  assert.doesNotMatch(calculatedOnly, /OPERATION|profile-operator-kicker/);
  assert.match(calculatedOnly, /profile-operator-list/);
  assert.doesNotMatch(calculatedOnly, /<div class="profile-operator">/);
  assert.match(calculatedOnly, /data-profile-operator="calculate" data-execution-form="compute"/);
});

test("profile detail grain uses the shared resolution hierarchy and highlights its resolution", () => {
  const { content } = renderCatalog({ catalogs: { summary: {}, configuration: {
    functions: {}, dimensions: {
      machine: { name: "Machine", resolutions: {
        unit: { key: "machine_id", type: "string" },
        series: { key: "series_id", type: "string", parent: "unit" },
      } },
      time: { name: "Time", resolutions: { day: { key: "day", type: "date" } } },
    },
    profiles: { sample: { grain: [
      { dimension: "machine", resolution: "series" }, { dimension: "time", resolution: "day" },
    ],
      features: { machine_id: {} }, operators: {} } },
  } } }, "profiles");
  assert.match(content, /Grain, row scope, and ordering\./);
  const grain = content.match(/<div class="profile-grain-hierarchies">[\s\S]*?<\/div>/)[0];
  assert.match(grain, /class="profile-grain-hierarchies"/);
  assert.equal((grain.match(/class="profile-grain-dimension"/g) || []).length, 2);
  assert.match(grain, /<h4 class="profile-grain-dimension-name"><i class="site-icon icon--dimensions profile-detail-icon" data-lucide="axis-3d" aria-hidden="true"><\/i><span>Machine<\/span><\/h4>/);
  assert.match(grain, /aria-label="Resolution hierarchy"/);
  assert.match(grain, /data-resolution-id="unit" data-parent-resolution=""/);
  assert.match(grain, /data-resolution-id="series" data-parent-resolution="unit"[\s\S]*?<article class="dimension-resolution-card profile-resolution-highlight">/);
  assert.match(grain, /data-resolution-id="day" data-parent-resolution=""[\s\S]*?<article class="dimension-resolution-card profile-resolution-highlight">/);
  assert.doesNotMatch(grain, /machine_id|series_id/);
});

test("profile grain hierarchies use a responsive two-column layout", async () => {
  const css = await readFile(new URL("../css/spec.css", root), "utf8");
  assert.match(css, /\.profile-grain-hierarchies\s*\{[^}]*grid-template-columns:\s*repeat\(auto-fit,\s*minmax\(min\(100%,\s*280px\),\s*1fr\)\)/);
  assert.match(css, /\.profile-grain-hierarchies\s*\{[^}]*margin-top:\s*24px/);
  assert.match(css, /\.profile-grain-dimension-name\s*\{[^}]*font:\s*600 15px\/1\.5 var\(--font-body\)/);
});

test("feature and function type displays use matching data type icons", () => {
  const data = { catalogs: {
    summary: {
      feature_count: 1, computed_feature_count: 0,
      feature_buckets: { input: 1, intermediate: 0, output: 0 }, function_count: 1,
    },
    configuration: {
      dimensions: {},
      functions: { load: { returns: "dataframe", name: "Load", description: "Read <telemetry> & timestamps." } },
      profiles: { telemetry: {
        grain: [], features: { temperature: { name: "Temperature", type: "float64" } },
        operators: { load: {
          role: "assembly",
          execution_form: "compute + merge",
          binding_roles: ["compute", "merge"],
          grain_relationships: [
            { source_profile: "source", relationship: "collapse" },
            { source_profile: null, relationship: "not_applicable" },
          ],
          name: "Read Telemetry",
          compute: { function: "load", args: { source: "telemetry.csv" } },
          merge: { function: "merge" },
          interface: { outputs: ["$features.temperature"] },
        } },
      } },
    },
    function_groups: { Uncategorized: { load: {
      name: "Load", returns: "dataframe", args: {
        source: { type: "dataframe", description: "Declared source <path>" },
        path: { type: "string" },
      },
      description: "Read <telemetry> & timestamps.",
      doc: { params: { source: "Input table", path: "Source location" } },
      return_type: "pandas.DataFrame",
      python_args: { source: "pyarrow.Table", path: "str" },
    } } },
  }, stages: [{ steps: [{
    profile: "telemetry", operator_id: "load", role: "compute",
    args: { source: { type: { function: "string" }, value: "telemetry.csv" } },
  }] }] };
  const { content: featureContent, context: featureContext } = renderCatalog(data, "features");
  assert.match(featureContent, /data-lucide="hash"[^>]*data-type="float64"/);
  const featureCard = featureContent.match(/<article id="feature-telemetry-temperature"[\s\S]*?<\/section>\s*<\/article>/)[0];
  assert.match(featureCard, /<dt>Data type<\/dt>/);
  assert.match(featureCard, /<h2[^>]*>[\s\S]*?<span>Temperature<\/span><\/span><\/h2>/);
  assert.doesNotMatch(featureCard, /<p class="mt-1 font-mono text-xs text-slate-500">temperature<\/p>/);
  assert.match(featureCard, /<span>Produced by operator<\/span>[\s\S]*?<h4>Read Telemetry<\/h4>/);
  assert.match(featureCard, /<section class="mt-6" aria-label="Producing operator">[\s\S]*<\/section>\s*<\/article>$/);
  assert.doesNotMatch(featureCard, /Producing function:|<span class="font-mono text-cyan-100">|Unspecified/);
  assert.match(featureCard, /profile-operator-function">[\s\S]*?<a href="\?view=functions#function-load">Load<\/a>/);
  assert.match(featureCard, /Output features<\/dt><dd><code>Temperature<\/code>/);
  assert.match(featureCard, /<dt>Unit<\/dt><dd><span class="feature-meta-unit">Not specified<\/span>/);
  assert.match(featureCard, /data-feature-role="Input"|ui-badge--blue">Input<\/span>/);
  assert.match(featureCard, /data-lucide="hash"[^>]*data-type="float64"/);
  assert.match(featureCard, /class="site-icon icon--assembly profile-detail-icon" data-lucide="blocks"/);
  const profileContent = renderCatalog(data, "profiles").content;
  const profileOperator = profileContent.match(/<article id="operator-telemetry-load"[\s\S]*?<\/article>/)[0];
  const featureOperator = featureCard.match(/<article id="feature-temperature-operator-telemetry-load"[\s\S]*?<\/article>/)[0];
  assert.notEqual(featureOperator.replace("feature-temperature-operator-telemetry-load", "operator-telemetry-load"),
    profileOperator);
  assert.match(profileOperator, /class="profile-operator-header"[\s\S]*profile-operator-merge-badge-icon" data-lucide="git-merge"[\s\S]*Merge<\/span>/);
  assert.match(profileOperator, /<th scope="col">Argument<\/th><th scope="col">Spec value<\/th>/);
  assert.doesNotMatch(profileOperator, /Resolved value/);
  assert.doesNotMatch(profileOperator, /Source profiles|profile-operator-source|Grain: Collapse|Output dataset|profile-operator-target|class="profile-operator-merge"/);
  assert.match(featureOperator, /<summary>Arguments<\/summary>/);
  assert.match(featureOperator, /<th scope="col">Argument<\/th><th scope="col">Spec value<\/th>/);
  assert.doesNotMatch(featureOperator, /Resolved value/);
  const featureComputeBox = featureOperator.slice(
    featureOperator.indexOf('<div class="profile-operator-compute">'),
    featureOperator.indexOf('<span class="profile-operator-flow-arrow"', featureOperator.indexOf('<div class="profile-operator-compute">')),
  );
  assert.match(featureComputeBox, /<details class="profile-operator-bindings profile-operator-bindings-inline ui-disclosure ui-disclosure--inline"><summary>Arguments<\/summary>/);
  assert.match(featureOperator, /<td><code class="language-json">telemetry\.csv<\/code><\/td>/);
  assert.match(featureOperator, /class="profile-operator-signature" title="Function signature: 0→1"\s+aria-label="Function signature: 0→1"[\s\S]*?class="site-icon icon--datasets profile-operator-signature-icon" data-lucide="table-2"/);
  assert.match(featureOperator, /<div class="profile-operator-function-link">\s*<i[^>]*class="site-icon icon--functions profile-operator-function-icon" data-lucide="square-function"[^>]*><\/i>\s*<a href="\?view=functions#function-load">Load<\/a>/);
  assert.match(featureOperator, /href="\?view=profiles#profile-source">source<\/a>[\s\S]*?Grain: Collapse/);
  assert.match(featureOperator, /Source unavailable[\s\S]*?Grain: Not Applicable/);
  assert.doesNotMatch(profileOperator, /Output fragment/);
  assert.ok(featureOperator.indexOf("Output fragment") < featureOperator.indexOf('class="profile-operator-merge"'));
  assert.match(featureOperator, /href="\?view=functions#function-merge">merge<\/a>[\s\S]*?Output dataset/);
  assert.match(profileOperator, /profile-operator-flow-side profile-operator-flow-side--compact/);
  assert.match(featureOperator, /profile-operator-flow-side">\s*<div class="profile-operator-node-label"/);
  assert.ok(featureOperator.indexOf("Input features") < featureOperator.indexOf("profile-operator-compute"));
  assert.ok(featureOperator.indexOf("profile-operator-compute") < featureOperator.indexOf("Output features"));
  assert.equal((featureOperator.match(/class="profile-operator-flow-arrow"/g) || []).length, 4);
  assert.match(featureOperator, /role="group" aria-label="Operator data flow"/);
  assert.ok(featureOperator.indexOf("<summary>Arguments</summary>") < featureOperator.indexOf("Output features"));
  const withoutInvocations = renderCatalog({ ...data, stages: [] }, "profiles").content;
  assert.match(withoutInvocations, /<details class="profile-operator-bindings profile-operator-bindings-inline ui-disclosure ui-disclosure--inline"><summary>Arguments<\/summary>[\s\S]*?<dt>source<\/dt><dd><code>telemetry\.csv<\/code>/);
  assert.match(featureContent, /data-category="float64" data-count="1"/);
  assert.match(featureContent, /data-lucide="hash"[^>]*><\/i><span>Temperature<\/span>/);
  assert.match(featureContext, /href="#feature-telemetry-temperature"[\s\S]*?data-lucide="hash"/);
  const featureLink = featureContext.match(/<a href="#feature-telemetry-temperature">[\s\S]*?<\/a>/)[0];
  assert.doesNotMatch(featureLink, /data-lucide="sigma"/);
  const functionContent = renderCatalog(data, "functions").content;
  const returnMetadata = functionContent.match(/<section class="function-metadata-entry" aria-label="Returns">[\s\S]*?<\/section>/)[0];
  assert.match(returnMetadata, /<p class="function-return-type"><span class="data-type-label">[\s\S]*?data-lucide="table-2"[^]*?class="data-type-label-text">pandas\.DataFrame/);
  const argumentTable = functionContent.match(/<table class="ui-table function-arguments-table">[\s\S]*?<\/table>/)[0];
  assert.match(argumentTable, /<th scope="col">Argument<\/th><th scope="col">Python type<\/th><th scope="col">Description<\/th>/);
  assert.match(argumentTable, /<code>source<\/code><\/th>\s*<td><span class="data-type-label">[\s\S]*?data-type="pyarrow.Table"[^]*?class="data-type-label-text">pyarrow.Table[\s\S]*?<td>Declared source &lt;path&gt;<\/td>/);
  assert.match(argumentTable, /<code>path<\/code><\/th>\s*<td><span class="data-type-label">[\s\S]*?data-type="str"[^]*?class="data-type-label-text">str[\s\S]*?<td>Source location<\/td>/);
  assert.match(functionContent, /<p data-function-description[^>]*>Read &lt;telemetry&gt; &amp; timestamps\.<\/p>/);
  assert.doesNotMatch(argumentTable, />dataframe<|>string<|>data-type/);
});

test("feature details show metadata and direct used-by badges below the operator", () => {
  const { content } = renderCatalog({ catalogs: { summary: {
    feature_buckets: { input: 1, intermediate: 1, output: 1 },
  }, configuration: {
    dimensions: {},
    functions: {
      read: { returns: "dataframe" },
      calculate: { returns: "dataframe" },
    },
    profiles: { telemetry: {
      grain: [],
      features: {
        raw: { name: "Raw temperature", type: "float64", unit: "C" },
        adjusted: { name: "Adjusted temperature", type: "float64", unit: "C" },
        offset: { name: "Temperature offset", type: "float64" },
        alarm: { name: "High temperature alarm", type: "boolean" },
      },
      operators: {
        load: {
          execution_form: "compute", binding_roles: ["compute"],
          grain_relationships: [], produces_target_features: false,
          compute: { function: "read" },
          interface: { inputs: [], outputs: ["$features.raw"] },
        },
        normalize: {
          execution_form: "compute", binding_roles: ["compute"],
          grain_relationships: [], produces_target_features: true,
          compute: { function: "calculate" },
          interface: { inputs: ["$features.raw"], outputs: ["$features.adjusted", "$features.offset"] },
        },
        flag: {
          execution_form: "compute", binding_roles: ["compute"],
          grain_relationships: [], produces_target_features: true,
          compute: { function: "calculate" },
          interface: { inputs: ["$features.adjusted"], outputs: ["$features.alarm"] },
        },
      },
    } },
  } } }, "features");
  const card = id => content.match(new RegExp(`<article id="feature-telemetry-${id}"[\\s\\S]*?<\\/section>\\s*<\\/article>`))[0];
  const raw = card("raw");
  assert.doesNotMatch(raw, /Depends on|Showing only direct dependencies|aria-label="Dependencies"/);
  assert.match(raw, /ui-badge--blue">Input<\/span>/);
  assert.match(raw, /data-type-label-text">float64<\/span>/);
  assert.match(raw, /feature-meta-unit">C<\/span>/);
  const metadata = raw.match(/<dl class="feature-meta">[\s\S]*?<\/dl>/)[0];
  assert.deepEqual([...metadata.matchAll(/<dt>(.*?)<\/dt>/g)].map(match => match[1]),
    ["Role", "Data type", "Unit", "Profile"]);
  assert.match(metadata, /href="\?view=profiles#profile-telemetry"><i[^>]*data-lucide="layers-2"[^>]*><\/i><span>telemetry<\/span>/);
  assert.match(raw, /aria-label="Used by feature">[\s\S]*?<span>Used by feature<\/span>[\s\S]*?href="\?view=features#feature-telemetry-adjusted">Adjusted temperature<\/a>/);
  assert.match(raw, /aria-label="Used by feature">[\s\S]*?href="\?view=features#feature-telemetry-offset">Temperature offset<\/a>/);
  const usedBy = raw.match(/<section class="mt-6" aria-label="Used by feature">[\s\S]*?<\/section>/)[0];
  assert.doesNotMatch(usedBy, /High temperature alarm|Depends on|<p/);

  const adjusted = card("adjusted");
  assert.doesNotMatch(adjusted, /Operator lineage|operator-lineage-preview/);
  const operatorBox = adjusted.match(/<section class="mt-6" aria-label="Producing operator">[\s\S]*?<\/section>/)[0];
  assert.match(operatorBox, /profile-operator-header[\s\S]*profile-operator-contract[\s\S]*profile-operator-compute/);
  assert.match(operatorBox, /Output features<\/dt><dd><code>Adjusted temperature<\/code><code>Temperature offset<\/code>/);
  assert.match(operatorBox, /Input features<\/dt><dd><code>Raw temperature<\/code>/);
  assert.doesNotMatch(operatorBox, /profile-operator-merge-indicator|Execution form|Grain relationship/);
  assert.match(card("offset"), /id="feature-offset-operator-telemetry-normalize"/);
  const ids = [...content.matchAll(/\bid="([^"]+)"/g)].map(match => match[1]);
  assert.equal(new Set(ids).size, ids.length);
  assert.match(adjusted, /ui-badge--amber">Intermediate<\/span>/);
  assert.match(adjusted, /aria-label="Producing operator">[\s\S]*<\/section>\s*<section class="mt-6" aria-label="Used by feature">[\s\S]*href="\?view=features#feature-telemetry-alarm">High temperature alarm<\/a>[\s\S]*<\/section>\s*<\/article>$/);

  const alarm = card("alarm");
  assert.match(alarm, /ui-badge--green">Output<\/span>/);
  assert.match(alarm, /feature-lineage-empty">None declared<\/span>/);
});

test("dimension details distinguish the dimension from its nested resolution levels", async () => {
  const { context, content } = renderCatalog({
    catalogs: {
      summary: { dimension_count: 1 },
      configuration: { dimensions: {
        location: { name: "Location", resolutions: {
          country: { name: "Country name", key: "country_id", type: "string" },
          city: { key: "city_id", type: "string", parent: "country" },
          site_level: { key: "site_id", type: "integer", parent: "city" },
        } },
      }, profiles: {
        country_summary: { name: "Country summary", grain: [{ dimension: "location", resolution: "country" }] },
        site_summary: { grain: [{ dimension: "location", resolution: "site_level" }] },
        daily_summary: { grain: [{ dimension: "time", resolution: "day" }] },
      } },
    },
  }, "dimensions");
  assert.match(content, /data-dimension-label[^>]*hidden>Dimension<\/p>/);
  assert.doesNotMatch(content, /<p[^>]*>location<\/p>/);
  assert.match(content, /aria-label="Resolution levels"/);
  assert.match(content, /<h3 class="ui-section-title profile-detail-subheading"><i class="site-icon icon--resolutions profile-detail-icon" data-lucide="scan-square" aria-hidden="true"><\/i><span>Resolution levels<\/span><\/h3>/);
  assert.match(content, /Resolution levels, from parent to child\./);
  assert.match(content, /<h3 class="dimension-resolution-id"><span class="typed-name"[^>]*><i data-lucide="case-sensitive"[^>]*><\/i><span>Country name<\/span>/);
  assert.match(content, /<h3 class="dimension-resolution-id"><span class="typed-name"[^>]*><i data-lucide="case-sensitive"[^>]*><\/i><span>city<\/span>/);
  assert.match(content, /<span class="typed-name" title="integer" aria-label="site_level \(integer\)"><i data-lucide="hash"[^>]*><\/i><span>site_level<\/span>/);
  const hierarchy = content.match(/<ul aria-label="Resolution hierarchy"[\s\S]*?<\/section>/)[0];
  assert.doesNotMatch(hierarchy, /country_id|city_id|site_id|data-type-label-text|>string<|>integer</);
  assert.match(hierarchy, /id="dimension-resolution-location-country" data-resolution-id="country"/);
  assert.match(hierarchy, /id="dimension-resolution-location-city" data-resolution-id="city"/);
  assert.match(content, /data-resolution-id="city" data-parent-resolution="country"/);
  assert.match(content, /data-resolution-id="site_level" data-parent-resolution="city"/);
  assert.equal((content.match(/class="dimension-resolution-children"/g) || []).length, 2);
  assert.match(context, /href="#dimension-location"[\s\S]*?href="#dimension-resolution-location-country"[\s\S]*?data-lucide="scan-square"[^]*?<span class="context-link-label">Country name<\/span>[\s\S]*?href="#dimension-resolution-location-city"/);
  assert.match(content, /aria-label="Profile usage"[\s\S]*?<span>Used by profiles<\/span>/);
  const [styles, navigation] = await Promise.all([
    readFile(new URL("../css/spec.css", root), "utf8"),
    readFile(new URL("../js/catalogs/catalog_navigation.js", root), "utf8"),
  ]);
  assert.match(navigation, /card\.classList\.toggle\("dimension-resolution-selected", card\.parentElement === target\)/);
  assert.match(styles, /\.dimension-resolution-card\.dimension-resolution-selected/);
  assert.match(styles, /\.dimension-context-resolutions\s*\{[^}]*margin-left:\s*20px/);
  assert.doesNotMatch(styles.match(/\.dimension-context-resolutions\s*\{[^}]*\}/)[0], /border-left/);
  assert.match(styles, /\.dimension-context-resolutions a\s*\{[^}]*font-size:\s*inherit/);
  assert.match(content, /aria-label="Profile usage"[\s\S]*?href="\?view=profiles#profile-country_summary">Country summary<\/a>[\s\S]*?<code>Country name<\/code>/);
  assert.match(content, /href="\?view=profiles#profile-site_summary">site_summary<\/a>[\s\S]*?<code>site_level<\/code>/);
  assert.doesNotMatch(content, /Resolution: <code>/);
  assert.doesNotMatch(content, /daily_summary/);
  assert.doesNotMatch(content, /Parent resolution:|Top-level resolution|dimension-resolution-level|dimension-resolution-fields/);
});

test("dimension context orders resolutions from coarse to fine regardless of declaration order", () => {
  const context = catalogContext({ catalogs: { configuration: { dimensions: {
    location: { resolutions: {
      site: { parent: "city" },
      city: { parent: "country" },
      country: {},
    } },
  } } } }, "dimensions");
  assert.deepEqual([...context.matchAll(/href="#dimension-resolution-location-([^"]+)"/g)]
    .map(([, id]) => id), ["country", "city", "site"]);
});

test("resolution navigation filters exact profile usage and restores dimension usage", t => {
  const resolution = id => ({ dataset: { usageResolution: id }, hidden: false });
  const country = resolution("country");
  const city = resolution("city");
  const usages = [
    { hidden: false, querySelectorAll: () => [country] },
    { hidden: false, querySelectorAll: () => [city] },
  ];
  const usageList = { hidden: false, querySelectorAll: () => usages };
  const empty = { hidden: true };
  const dimension = {
    id: "dimension-location",
    dataset: {},
    querySelector(selector) {
      if (selector === "[data-dimension-usage-list]") return usageList;
      if (selector === "[data-dimension-usage-empty]") return empty;
      return { textContent: "Location" };
    },
    contains: target => targets.includes(target),
  };
  const targets = ["country", "city", "unused"].map(id => ({
    id: `dimension-resolution-location-${id}`,
    dataset: { resolutionId: id },
    contains: () => false,
    scrollIntoView() {},
  }));
  const overview = {
    id: "overview", contains: () => false, querySelector: () => null,
  };
  const links = [overview, dimension, ...targets].map(target => ({
    hash: `#${target.id}`, setAttribute() {}, removeAttribute() {}, addEventListener() {},
  }));
  const panel = { dataset: { contextLabel: "dimensions" }, querySelectorAll: () => links };
  const heading = {
    querySelector: () => ({ cloneNode: () => ({}) }), setAttribute() {},
  };
  const title = { textContent: "Dimensions" };
  const elements = new Map([overview, dimension, ...targets].map(target => [target.id, target]));
  const globals = {
    requestAnimationFrame: () => 1,
    cancelAnimationFrame() {},
    document: {
      title: "Dimensions",
      createElement: () => ({}),
      getElementById: id => id === "catalog-context" ? panel : elements.get(id),
      querySelector: selector => selector === "main h1 span" ? title
        : selector === "main h1" ? heading : null,
      querySelectorAll: selector => selector === "main [data-context-item]" ? [overview, dimension] : [],
    },
    location: { hash: `#${targets[0].id}` },
    history: {},
    window: { scrollTo() {} },
  };
  for (const [key, value] of Object.entries(globals)) {
    const descriptor = Object.getOwnPropertyDescriptor(globalThis, key);
    Object.defineProperty(globalThis, key, { configurable: true, value });
    t.after(() => {
      if (descriptor) Object.defineProperty(globalThis, key, descriptor);
      else delete globalThis[key];
    });
  }
  const navigation = initializeCatalog(new AbortController().signal);
  assert.deepEqual(usages.map(usage => usage.hidden), [false, true]);
  assert.equal(empty.hidden, true);
  for (const [target, expected] of [[targets[1], [true, false]], [targets[2], [true, true]], [dimension, [false, false]]]) {
    location.hash = `#${target.id}`;
    navigation.update();
    assert.deepEqual(usages.map(usage => usage.hidden), expected);
    assert.equal(usageList.hidden, expected.every(Boolean));
    assert.equal(empty.hidden, !usageList.hidden);
  }
});

test("Dimensions overview shows resolution charts without number cards or overview heading", () => {
  const { content } = renderCatalog({
    catalogs: {
      summary: { dimension_count: 2 },
      configuration: { dimensions: {
        location: { name: "Location", resolutions: {
          country: { type: "string" },
          city: { type: "string", parent: "country" },
        } },
        time: { name: "Time", resolutions: {
          day: { type: "date" },
        } },
      } },
    },
  }, "dimensions");
  const overview = content.slice(0, content.indexOf('<div class="space-y-8">'));

  assert.match(overview, /<h3>Resolutions by type<\/h3>/);
  assert.match(overview, /<h3>Resolutions by dimension<\/h3>/);
  assert.match(overview, /data-category="string" data-count="2"/);
  assert.match(overview, /data-category="date" data-count="1"/);
  assert.match(overview, /data-category="Location" data-count="2"/);
  assert.match(overview, /data-category="Time" data-count="1"/);
  assert.match(overview, /icon--dimensions h-4 w-4 shrink-0" data-lucide="axis-3d"/);
  assert.match(overview, /class="catalog-charts lg:grid-cols-2"/);
  assert.doesNotMatch(overview, /Dimensions overview|data-stat=/);
});

test("Stages overview shows only the invocations-by-stage chart", () => {
  const { content } = renderCatalog({
    catalogs: { summary: {}, configuration: {} },
    plan: {
      stage_count: 1, invocation_count: 2, max_parallel_invocations: 2,
      dependency_count: 1, invocation_role_counts: [["compute", 2]],
    },
    stages: [{ stage: 1, steps: [] }],
  }, "stages");
  const overview = content.slice(0, content.indexOf('<div class="space-y-8">'));

  assert.match(overview, /<h3>Invocations by stage<\/h3>/);
  assert.match(overview, /data-category="Stage 1" data-count="0"/);
  assert.equal((overview.match(/class="ui-panel ui-chart"/g) || []).length, 1);
  assert.doesNotMatch(overview, /<h2[^>]*>Stages overview<\/h2>/);
  assert.doesNotMatch(overview, /data-stat=|Invocations by operator kind/);
});

test("Features overview shows role and data type charts without summary cards", () => {
  const data = {
    catalogs: {
      configuration: {
        functions: { load: {} },
        profiles: {
          readings: {
            features: { temperature: { type: "float" }, label: { type: "string" } },
            grain: [],
            operators: { load: {
              compute: { function: "load" },
              interface: { outputs: ["$features.temperature", "$features.label"] },
            } },
          },
        },
      },
      summary: {
        feature_buckets: { input: 3, intermediate: 2, output: 1 },
        feature_count: 6, computed_feature_count: 2,
      },
    },
  };
  const { content } = renderCatalog(data, "features");
  assert.match(content, /data-section-count class="ui-badge">6 features<\/span>/);
  assert.match(content, /aria-label="Features overview"/);
  assert.doesNotMatch(content, /<h2[^>]*>Features overview<\/h2>|data-stat=/);
  assert.match(content, /data-category="input" data-count="3"/);
  assert.match(content, /data-category="intermediate" data-count="2"/);
  assert.match(content, /data-category="output" data-count="1"/);
  const roleChart = content.match(/<h3>Features by role<\/h3>[\s\S]*?<\/section>/)[0];
  assert.doesNotMatch(roleChart, /ui-panel-meta|total 6/);
  assert.match(roleChart, /icon--input h-4 w-4 shrink-0" data-lucide="arrow-right-to-line"/);
  assert.match(roleChart, /icon--intermediate h-4 w-4 shrink-0" data-lucide="workflow"/);
  assert.match(roleChart, /icon--output h-4 w-4 shrink-0" data-lucide="arrow-right-from-line"/);
  assert.match(roleChart, /class="ui-chart-tooltip" tabindex="0" data-tooltip="Inputs are source features counted per profile\. Intermediate features are used by another calculation; other calculated features are outputs\."/);
  assert.doesNotMatch(content, /Vectorized features: 2|Features by profile/);
  assert.match(content, /<h3>Features by data type<\/h3>/);
  assert.match(content, /data-category="float" data-count="1"/);
  assert.match(content, /data-category="string" data-count="1"/);
  assert.match(content, /<div class="catalog-charts lg:grid-cols-2">/);
});

test("catalog overview navigation uses the appropriate label and profile cards show profile size", () => {
  const data = {
    catalogs: {
      configuration: { profiles: {
        small: { name: "Small", category: "Realtime", grain: [{ dimension: "time", resolution: "day" }], features: { temperature: {} }, operators: {
          read: { compute: { function: "calculate" }, interface: { inputs: [], outputs: [] } },
        } },
        large: { name: "Large", category: "Batch", grain: [], features: {}, operators: {
          read: { compute: { function: "calculate" }, interface: { inputs: [], outputs: [] } },
          transform: { compute: { function: "calculate" }, interface: { inputs: [], outputs: [] } },
          write: { compute: { function: "calculate" }, interface: { inputs: [], outputs: [] } },
        } },
      }, dimensions: { time: { name: "Time", resolutions: { day: { id: "day" } } } }, functions: { calculate: { name: "Calculate", returns: "dataframe" } } },
      summary: { feature_buckets: {}, feature_count: 0 },
      function_groups: {},
    },
    plan: { invocation_role_counts: [] },
    stages: [],
  };
  const { content, context } = renderCatalog(data, "profiles");
  assert.match(context, /href="#overview"[\s\S]*?data-lucide="layout-grid"[\s\S]*?>Overview/);
  assert.match(content, /aria-label="Profiles overview"/);
  assert.match(content, /<h1[^]*?<span>Profiles<\/span><\/h1>[^]*?<p data-section-description[^>]*>A profile defines computational operators required to assemble a dataset at a specific grain\.<\/p>/);
  assert.doesNotMatch(content, /profile-summary-note/);
  assert.doesNotMatch(content, /<h2[^>]*>Profiles overview<\/h2>/);
  assert.equal((content.match(/class="profile-summary-card"/g) || []).length, 2);
  assert.match(content, /<div class="profile-summary-grain" aria-label="Profile grain">\s*<span class="profile-summary-grain-empty">No grain defined<\/span>/);
  assert.doesNotMatch(content, /<h3>Large<\/h3>\s*<span class="profile-summary-grain-empty">No grain defined<\/span>/);
  assert.match(content, /href="#profile-small"[\s\S]*?class="profile-summary-size"><strong>1<\/strong><i class="site-icon icon--operators profile-summary-operator-icon" data-lucide="sigma"/);
  assert.match(content, /href="#profile-large"[\s\S]*?class="profile-summary-size"><strong>3<\/strong><i class="site-icon icon--operators profile-summary-operator-icon" data-lucide="sigma"/);
  assert.match(content, /relative profile size/);
  assert.match(content, /profile-summary-grain-path" aria-label="Time dimension at day resolution"[^]*?<span class="profile-summary-grain-badge profile-summary-grain-resolution">[^]*?icon--resolutions profile-summary-grain-icon" data-lucide="scan-square"[^]*?<code>day<\/code><\/span>/);
  assert.doesNotMatch(content.match(/<div class="profile-summary-grain" aria-label="Profile grain">[\s\S]*?<\/div>/)[0], /profile-summary-grain-dimension|profile-summary-grain-relation/);
  assert.match(content, /profile-summary-grain-icon/);
  assert.doesNotMatch(content, /<span>Dimension<\/span>|<span>Resolution<\/span>/);
  const overview = content.slice(0, content.indexOf('<div class="space-y-8">'));
  assert.doesNotMatch(overview, /<code>small<\/code>|<code>large<\/code>|\b1 features\b/);
  assert.doesNotMatch(content, /Profiles stats|Profiles by category|data-stat=/);
});

test("catalog overviews use the shared dashboard icon and summary panels", () => {
  const data = {
    catalogs: {
      configuration: { profiles: {}, dimensions: {} },
      summary: { feature_buckets: {}, feature_count: 0 },
      function_groups: {},
    },
    plan: { invocation_role_counts: [] },
    stages: [],
  };
  for (const view of ["features", "functions", "dimensions", "stages"]) {
    const { content, context } = renderCatalog(data, view);
    const title = view[0].toUpperCase() + view.slice(1);
    assert.match(context, /href="#overview"[\s\S]*?data-lucide="layout-grid"[\s\S]*?>Overview/);
    assert.match(content, new RegExp(view === "dimensions"
      ? 'aria-label="Dimension resolution charts"'
      : `aria-label="${title} overview"`));
    if (view === "features" || view === "functions") {
      assert.doesNotMatch(content, /<h2[^>]*>Features overview<\/h2>|data-stat=/);
      if (view === "functions") {
        assert.doesNotMatch(content, /<h2[^>]*>Functions overview<\/h2>/);
      }
    } else if (view === "dimensions") {
      assert.doesNotMatch(content, /<h2[^>]*>Dimensions overview<\/h2>|data-stat=/);
    } else if (view === "stages") {
      assert.doesNotMatch(content, /<h2[^>]*>Stages overview<\/h2>|data-stat=/);
    } else {
      assert.match(content, new RegExp(`<h2 class="ui-section-title mb-6">${title} overview</h2>`));
      assert.match(content, /class="ui-panel" data-stat=/);
    }
    assert.match(content, /class="ui-panel ui-chart"/);
    assert.doesNotMatch(content + context, />Stats| stats/);
  }
});

test("shared components escape content, omit decorative metric icons, and handle empty charts", () => {
  assert.match(badge("<role>", "green"), />&lt;role&gt;<\/span>/);
  assert.doesNotMatch(statistic("Types", 2), /data-lucide/);
  assert.match(heading("Profiles", ""), /data-section-description[^>]*hidden/);
  assert.doesNotMatch(contextHeader("Preview", "preview", "preview-context"), /<h1/);
  const chart = distribution("<Title>", [["<name>", 0, "#target"]], { total: 0 });
  assert.match(chart, /&lt;Title&gt;/);
  assert.match(chart, /href="#target"/);
  assert.match(chart, /width:0%/);
  assert.match(chart, /class="h-3 overflow-hidden rounded-full bg-slate-800"/);
  assert.match(chart, /class="break-words text-slate-400"/);
  assert.doesNotMatch(chart, /NaN|Infinity|<name>/);
  assert.match(distribution("Empty", []), /No categories to display/);
});

test("chart category labels are explicitly left aligned in the shared chart styles", async () => {
  const styles = await readFile(new URL("../css/base.css", root), "utf8");
  assert.match(styles, /\.ui-chart-row\s*>\s*:first-child\s*\{\s*text-align:\s*left;/);
  assert.match(styles, /\.ui-chart-row\s*\{[^}]*padding:\s*6px/);
  assert.doesNotMatch(styles, /a\.ui-chart-row\s*\{[^}]*padding:/);
});

test("dashboard shows build, test and run summaries without an analytics journey section", () => {
  const content = dashboard({
    project: { name: "Example", spec_version: 3 },
    build: {
      built_at: "2026-11-25T09:00:00+03:00",
      build_version: 9, uptimely_version: "0.12.0",
      spec_source: "spec.spec:spec", code_language: "python",
    },
    catalogs: { summary: {} }, plan: { invocation_count: 2, stage_count: 1 },
  }, {
    test: {
      status: "failed",
      started_at: "2026-11-24T10:00:00Z",
      finished_at: "2026-11-24T10:00:01Z",
      cases: [{ status: "passed" }, { status: "failed" }],
    },
    run: {
      status: "succeeded", finished_at: "2026-11-24T11:00:00Z",
      duration_seconds: 1.2, invocations: { first: {} }, profiles: { pump: {} },
    },
  });
  assert.doesNotMatch(content, /View run information|href="\?view=run"/);
  assert.equal((content.match(/<summary>Details<\/summary>/g) || []).length, 3);
  assert.match(content, /Uptimely version/);
  assert.match(content, /<h2>Build<\/h2><p class="dashboard-result-meta"><time datetime="2026-11-25T09:00:00\+03:00">2026-\d{2}-\d{2} \d{2}:\d{2}:\d{2}<\/time>/);
  assert.match(content, /<h2>Test<\/h2><p class="dashboard-result-meta"><time datetime="2026-11-24T10:00:01Z">2026-\d{2}-\d{2} \d{2}:\d{2}:\d{2}<\/time>/);
  assert.match(content, /<h2>Run<\/h2><p class="dashboard-result-meta"><time datetime="2026-11-24T11:00:00Z">2026-\d{2}-\d{2} \d{2}:\d{2}:\d{2}<\/time>/);
  assert.match(content, /dashboard-status-indicator" role="img" aria-label="Succeeded" title="Succeeded">[\s\S]*?circle-check/);
  assert.match(content, /<h2>Test<\/h2>[\s\S]*?ui-badge ui-badge--red">[\s\S]*?failed/);
  assert.match(content, /dashboard-status-indicator" role="img" aria-label="succeeded" title="succeeded">[\s\S]*?circle-check/);
  assert.doesNotMatch(content, /ui-badge[^>]*green/);
  assert.match(content, /data-stat="Cases"/);
  assert.match(content, /class="dashboard-result-stats dashboard-result-stats--test"/);
  assert.match(content, /data-stat="Passed" data-value="1"/);
  assert.match(content, /data-stat="Failed" data-value="1"/);
  assert.match(content, /data-stat="Errors" data-value="0"/);
  assert.match(content, /data-stat="Duration" data-value="1\.200 s"/);
  assert.match(content, /class="dashboard-test-progress" role="img"[\s\S]*?1 passed, 1 failed, 0 errors/);
  assert.doesNotMatch(content, /Planned invocations|Stages/);
  assert.doesNotMatch(content, /Follow the analytics journey|spec-journey/);
  assert.doesNotMatch(content, /not a live execution monitor/);

  const successfulTest = dashboard({
    project: { name: "Example", spec_version: 3 },
    build: { built_at: "2026-11-25T09:00:00+03:00" },
    catalogs: { summary: {} },
    plan: { invocation_count: 0, stage_count: 0 },
  }, { test: { status: "passed", cases: [] } });
  assert.match(successfulTest, /dashboard-status-indicator" role="img" aria-label="passed" title="passed">[\s\S]*?circle-check/);
  assert.doesNotMatch(successfulTest, /ui-badge[^>]*green|>passed<\/span>/);
});

test("topology controls use topology labels while retaining graph hooks", () => {
  const { context } = lineage({
    graphs: { invocation_lineage: { nodes: [], links: [] }, invocation_style: {} },
  }, true);
  assert.match(context, /aria-label="Topology context"/);
  assert.match(context, /aria-label="Topology view"/);
  assert.match(context, /id="reset-lineage"[^>]*aria-label="Reset view"[^>]*title="Reset view"[^>]*>[\s\S]*?data-lucide="scan-search"/);
  assert.match(context, /id="invocation-node-details"/);
  assert.doesNotMatch(context, /Lineage context|Reset lineage/);
  assert.doesNotMatch(context, /show-operators/);
  assert.doesNotMatch(context, /Invocation flow|legend-dependency|legend-mainframe|lineage-guide-note/);
  assert.match(context, /id="dataset-legend"/);
  assert.doesNotMatch(context, /Parallel \/ unordered/);
  assert.match(context, /id="show-full-lineage"[^>]*aria-label="Select an invocation to change highlight scope"[^>]*aria-pressed="true"[^>]*disabled/);
  assert.match(context, /id="show-full-lineage"[^>]*><i data-lucide="route" aria-hidden="true"><\/i><\/button>/);
});

test("Dataset endpoint wording preserves scoped graph state", () => {
  for (const scoped of [false, true]) {
    const data = { graphs: {
      invocation_lineage: { nodes: [], links: [], is_scoped: scoped }, invocation_style: {},
    } };
    const { context, content } = lineage(data, true);
    assert.doesNotMatch(context, /Invocation flow/);
    const payload = JSON.parse(content.match(/id="graph-data"[^>]*>(.*?)<\/script>/)[1]);
    assert.equal(payload.is_scoped, scoped);
    assert.deepEqual(data.graphs.invocation_lineage, { nodes: [], links: [], is_scoped: scoped });
  }
});

test("lineage and topology reset controls use accessible icon-only buttons", () => {
  for (const topology of [false, true]) {
    const { context } = lineage({
      graphs: { feature_lineage: { nodes: [], links: [] }, feature_style: {},
        invocation_lineage: { nodes: [], links: [] }, invocation_style: {} },
    }, topology);
    const label = "Reset view";
    assert.match(context, new RegExp(`<button class="ui-button lineage-reset" id="reset-lineage" type="button" aria-label="${label}" title="${label}" aria-controls="lineage"><i[^>]*data-lucide="scan-search" aria-hidden="true"><\\/i><\\/button>`));
    const group = context.match(/<div class="lineage-buttons" role="group" aria-label="(?:Lineage|Topology) viewport">([\s\S]*?)<\/div>/)?.[1];
    assert.ok(group);
    assert.equal([...group.matchAll(/<button\b/g)].length, 3);
    assert.match(group, /data-zoom="1.25"[\s\S]*data-zoom="0.8"[\s\S]*id="reset-lineage"/);
    assert.doesNotMatch(context, />Reset (lineage|topology)</);
  }
});

test("feature lineage uses distinct feature and operator icons beside dimension controls", () => {
  const { context } = lineage({
    graphs: { feature_lineage: { nodes: [], links: [] }, feature_style: {} },
  }, false);
  assert.match(context, /class="lineage-control-groups">[\s\S]*data-dimension="3d"[\s\S]*class="ui-button lineage-operator-toggle"/);
  assert.match(context, /class="lineage-legend-item"><i[^>]*data-lucide="hash" aria-hidden="true"><\/i><span>Feature<\/span>/);
  assert.match(context, /id="operator-legend"><i[^>]*data-lucide="sigma" aria-hidden="true"><\/i><span>Operator<\/span>/);
  assert.match(context, /<button class="ui-button lineage-operator-toggle" id="show-operators" type="button" aria-label="Show operators" title="Show operators" aria-pressed="true" aria-controls="lineage"><i[^>]*data-lucide="sigma" aria-hidden="true"><\/i><\/button>/);
  assert.doesNotMatch(context, /type="checkbox"|>Show operators</);
});

test("2D and 3D controls use square and box icons with preserved selection and labels", () => {
  for (const topology of [false, true]) {
    const { context } = lineage({
      graphs: { feature_lineage: { nodes: [], links: [] }, feature_style: {},
        invocation_lineage: { nodes: [], links: [] }, invocation_style: {} },
    }, topology);
    for (const [dimension, name, pressed] of [["2d", "square", "true"], ["3d", "box", "false"]]) {
      const button = [...context.matchAll(/<button\b[^>]*>[\s\S]*?<\/button>/g)]
        .map(match => match[0]).find(markup => markup.includes(`data-dimension="${dimension}"`));
      assert.ok(button);
      assert.ok(button.includes(`title="Show ${dimension.toUpperCase()} view"`));
      assert.ok(button.includes(`aria-label="Show ${dimension.toUpperCase()} view"`));
      assert.ok(button.includes(`aria-pressed="${pressed}"`));
      assert.ok(button.includes(`aria-controls="lineage-${dimension}"`));
      assert.ok(button.includes(`data-lucide="${name}" aria-hidden="true"`));
      assert.doesNotMatch(button, />(2D|3D)<\/button>/);
    }
  }
});

test("every lineage and topology graph control has a tooltip matching its accessible label", () => {
  for (const topology of [false, true]) {
    const { context } = lineage({
      graphs: { feature_lineage: { nodes: [], links: [] }, feature_style: {},
        invocation_lineage: { nodes: [], links: [] }, invocation_style: {} },
    }, topology);
    const controls = context.slice(context.indexOf('<div class="lineage-control-groups">'),
      context.indexOf('<details class="lineage-legend-panel ui-disclosure"'));
    const buttons = [...controls.matchAll(/<button\b[^>]*>/g)].map(match => match[0]);
    assert.equal(buttons.length, 6);
    for (const button of buttons) {
      const title = button.match(/\btitle="([^"]+)"/)?.[1];
      const label = button.match(/\baria-label="([^"]+)"/)?.[1];
      assert.ok(title, button);
      assert.equal(title, label);
    }
  }
});

test("lineage and topology zoom buttons use the corresponding accessible icons", () => {
  for (const topology of [false, true]) {
    const { context } = lineage({
      graphs: { feature_lineage: { nodes: [], links: [] }, feature_style: {},
        invocation_lineage: { nodes: [], links: [] }, invocation_style: {} },
    }, topology);
    for (const [factor, name, label] of [["1.25", "zoom-in", "Zoom in"], ["0.8", "zoom-out", "Zoom out"]]) {
      const button = [...context.matchAll(/<button\b[^>]*>[\s\S]*?<\/button>/g)]
        .map(match => match[0]).find(markup => markup.includes(`data-zoom="${factor}"`));
      assert.ok(button);
      assert.ok(button.includes(`aria-label="${label}" title="${label}"`));
      assert.ok(button.includes(`data-lucide="${name}" aria-hidden="true"`));
      assert.doesNotMatch(button, />[+-]<\/button>/);
    }
  }
});

test("all lineage buttons share sizing and alignment with larger mobile touch targets", async () => {
  const styles = await readFile(new URL("../css/lineage.css", root), "utf8");
  const shared = styles.match(/\.lineage-control-groups \.ui-button \{([^}]+)\}/)[1];
  for (const rule of ["box-sizing: border-box", "display: inline-flex",
    "align-items: center", "justify-content: center", "flex-shrink: 0",
    "height: 40px", "min-width: 40px", "line-height: 1"]) {
    assert.ok(shared.includes(rule), rule);
  }
  const mobile = styles.slice(styles.indexOf("@media (max-width: 640px)"));
  assert.match(mobile, /\.lineage-control-groups \.ui-button \{ height: 44px; min-width: 44px; \}/);
  assert.match(mobile, /\.lineage-page \.mobile-context-bar \{[^}]*padding-block: 6px;/);
  assert.match(mobile, /\.lineage-page #lineage-context \{ padding-block: max\(22px, env\(safe-area-inset-bottom\)\); \}/);
});

test("lineage groups have additional horizontal spacing without changing spacing within groups", async () => {
  const [lineage, base] = await Promise.all([
    readFile(new URL("../css/lineage.css", root), "utf8"),
    readFile(new URL("../css/base.css", root), "utf8"),
  ]);
  assert.match(lineage, /\.lineage-control-groups \{[^}]*gap: 8px 12px;/);
  assert.match(base, /\.mobile-primary-controls \.lineage-control-groups \{[^}]*gap: 6px 10px;/);
  assert.match(base, /\.mobile-context-bar \{[^}]*padding: 6px 12px;/);
  assert.match(base, /\.mobile-primary-controls \{[^}]*padding: 0;/);
  assert.match(lineage, /\.lineage-buttons \{[^}]*gap: 4px;/);
});

test("stage cards share compact operator styling without invocation details", () => {
  const step = {
    invocation_id: "read", operator_id: "load", profile: "telemetry", dataset_label: "Telemetry",
    title: "Load telemetry", function: "load", function_label: "Load telemetry",
    role: "compute", result: "fragment", binding_roles: ["compute", "merge"],
    grain_relationships: [{ source_profile: "source", relationship: "same" }],
    input_features: [], output_features: ["Temperature"],
    args: {}, returns: { type: { engine: "DataFrame" } },
    row_context: null, depends_on_invocations: [],
  };
  const content = stageCards({ stages: [
    { stage: 1, steps: [step] },
    { stage: 2, steps: [{
      ...step, invocation_id: "merge", role: "merge", result: "target", title: "Merge telemetry",
      function: "merge", function_label: "Merge telemetry", input_features: ["Temperature"],
      merge_dataset: "$profiles.telemetry.dataset", fragment_source: "$outputs.read",
      merge_keys: ["pump_id"], row_context: { keys: ["pump_id"] },
      depends_on_invocations: [{ id: "read", function: "Load telemetry" }],
    }] },
    { stage: 3, steps: [{
      ...step, invocation_id: "effect", result: "none", uncontrolled: true, binding_roles: ["compute"],
      input_features: ["Temperature"], output_features: ["Notification"],
    }] },
    { stage: 4, steps: [{
      ...step, invocation_id: "emerge", result: "target", title: "Read constants",
      profile: "constants", dataset_label: "Constants",
      grain_relationships: [{ source_profile: null, relationship: "emerge" }],
    }] },
  ] });
  assert.equal((content.match(/class="profile-operator"/g) || []).length, 3);
  assert.equal((content.match(/<summary>Invocation details<\/summary>/g) || []).length, 0);
  assert.doesNotMatch(content, /<details[^>]*\bopen\b|Execution form|md:grid-cols|<dt>Grain relationship/);
  const computeCard = content.match(/<article id="invocation-read"[\s\S]*?<\/article>/)[0];
  const emergeCard = content.match(/<article id="invocation-emerge"[\s\S]*?<\/article>/)[0];
  assert.match(computeCard, /class="profile-operator-header"[\s\S]*profile-operator-merge-badge-icon" data-lucide="git-merge"[\s\S]*Merge<\/span>/);
  assert.doesNotMatch(content, /Compute binding|Output fragment|No dataset output/);
  assert.match(computeCard, /profile-operator-flow-side profile-operator-flow-side--compact/);
  assert.doesNotMatch(computeCard, /Output fragment/);
  assert.doesNotMatch(computeCard, /class="profile-operator-merge"/);
  assert.doesNotMatch(computeCard, /Source profiles|class="profile-operator-source"|Grain: Same/);
  assert.doesNotMatch(content, /id="invocation-merge"|Merge inputs|Merge keys/);
  assert.doesNotMatch(emergeCard, /Source profiles|No source profile|Grain: Emerge/);
  assert.doesNotMatch(emergeCard, /Output dataset|class="profile-operator-target"/);
  assert.match(content, /External effects/);
  assert.doesNotMatch(content, /href="\?view=functions#function-merge"/);
  assert.doesNotMatch(content, /href="\?view=profiles#operator-telemetry-load"/);
  assert.doesNotMatch(content, /id="stage-2"/);
  assert.doesNotMatch(content, /<dt>Merge keys<\/dt>|<dt>Fragment source<\/dt>/);
  assert.match(content, /Input features<\/dt><dd><code>Temperature<\/code>/);
  assert.match(content, /Output features \(logical\)<\/dt><dd><code>Notification<\/code>/);
  assert.doesNotMatch(content, /Python return \(ignored\)|Input-producing invocations/);
  assert.match(content, /return value is ignored/);
  const ids = [...content.matchAll(/\bid="([^"]+)"/g)].map(match => match[1]);
  assert.equal(new Set(ids).size, ids.length);
});

test("stage argument bindings prefix names with type icons and preserve typed values", () => {
  const content = stageCards({ stages: [{ stage: 1, steps: [{
    title: "Binding", role: "compute", execution_form: "compute",
    grain_relationships: [], function_label: "Calculate",
    feature: "score", returns: { type: { engine: "float" } },
    depends_on_invocations: [], row_context: null,
    args: { input: { value: "<unsafe>", type: {
      binding: "feature", function: "Series", engine: "float",
    } }, source: { value: "$params.source", type: {
      binding: null, function: "string", engine: null,
    } } },
  }] }] });
  assert.match(content, /<table class="ui-table">/);
  assert.match(content, /data-lucide="hash"[^>]*><\/i><span>input<\/span>/);
  assert.match(content, /<th scope="col">Argument<\/th><th scope="col">Resolved value<\/th>/);
  assert.match(content, /&lt;unsafe&gt;/);
  const operator = content.match(/<article id="invocation-"[\s\S]*?<\/article>/)[0];
  const computeBoxStart = operator.indexOf('<div class="profile-operator-compute">');
  const flowArrowStart = operator.indexOf('<span class="profile-operator-flow-arrow"', computeBoxStart);
  const computeBox = operator.slice(computeBoxStart, flowArrowStart);
  assert.match(computeBox, /<details class="profile-operator-bindings profile-operator-bindings-inline ui-disclosure ui-disclosure--inline"><summary>Arguments<\/summary>[\s\S]*?&lt;unsafe&gt;/);
  assert.match(content, /data-lucide="case-sensitive"[^>]*><\/i><span>source<\/span>/);
  const table = content.match(/<table class="ui-table">[\s\S]*?<\/table>/)[0];
  assert.doesNotMatch(table, /Data type|Binding type|Function type|Engine type|data-type-label-text|>float<|>string</);
  assert.doesNotMatch(content, /data-type="Series"|data-type="feature"/);
  assert.doesNotMatch(content, /parallel invocation/);
});

test("operator cards use a responsive input-function-output flow", async () => {
  const styles = await readFile(new URL("../css/spec.css", root), "utf8");
  assert.match(styles, /\.profile-operator-flow \{ display: flex;/);
  assert.match(styles, /\.profile-operator-header \{ display: flex; align-items: flex-start; justify-content: space-between;/);
  assert.match(styles, /\.profile-operator-flow-side--compact \.profile-operator-contract \{ margin-top: 0; \}/);
  assert.match(styles, /@container \(max-width: 680px\) \{[\s\S]*?\.profile-operator-flow \{ flex-direction: column;/);
  assert.match(styles, /@container \(max-width: 680px\) \{[\s\S]*?\.profile-operator-flow-arrow \{ display: none; \}/);
  assert.match(styles, /@container \(max-width: 900px\) \{[\s\S]*?\.profile-operator-flow-with-merge \{ flex-direction: column;/);
});

test("expandable panels use shared card-style disclosures", async () => {
  const styles = await readFile(new URL("../css/base.css", root), "utf8");
  const specStyles = await readFile(new URL("../css/spec.css", root), "utf8");
  assert.match(styles, /\.ui-disclosure \{[^}]*border: 1px solid var\(--color-border\)[^}]*border-radius: 8px/);
  assert.match(styles, /\.ui-disclosure > summary \{ display: flex; align-items: center; gap: 8px;/);
  assert.match(styles, /\.ui-disclosure\[open\] > summary \{ border-bottom: 1px solid var\(--color-border\)/);
  assert.match(styles, /\.ui-disclosure--inline \{ overflow: hidden; border: 1px solid #155e75;[\s\S]*?background: #0c202a;/);
  assert.match(styles, /\.ui-disclosure--inline > summary \{ box-sizing: border-box; width: 100%;/);
  const computeRule = specStyles.match(/\.profile-operator-compute \{([^}]*)\}/)[1];
  assert.doesNotMatch(computeRule, /border-left:/);
});

test("Spec navigation no longer links to the removed overview", () => {
  const markup = shell({ project: {} }, "features", "", "");
  assert.doesNotMatch(markup, /href="\?view=spec"/);
  assert.match(markup, /aria-label="Profiles" title="Profiles" href="\?view=profiles"/);
});

test("main menu sections have headings and separator styling", async () => {
  const markup = shell({ project: {} }, "build", "", "");
  for (const [key, title] of [
    ["build", "Build"], ["spec", "Specification"], ["codebase", "Codebase"],
    ["plan", "Plan"], ["test", "Test"], ["execution", "Execution"],
  ]) {
    assert.match(markup, new RegExp(`<section class="site-nav-group" aria-labelledby="nav-group-${key}">`));
    assert.match(markup, new RegExp(`<h2 class="site-nav-group-title" id="nav-group-${key}">${title}</h2>`));
  }
  const styles = await readFile(new URL("../css/base.css", root), "utf8");
  assert.match(styles, /\.site-nav-group \+ \.site-nav-group \{ border-top: 1px solid #33415580/);
  assert.match(styles, /\.site-nav\.labels-hidden \.site-nav-group-title \{[\s\S]*?clip-path: inset\(50%\)/);
});

test("desktop context menu scrolls its links without an outer scrollbar", async () => {
  const styles = await readFile(new URL("../css/base.css", root), "utf8");
  assert.match(styles, /\.site-context \{[^}]*overflow-y: hidden;/);
  assert.match(styles, /\.site-context \.context-links \{[^}]*overflow-y: auto;/);
  const mobile = styles.slice(styles.indexOf("@media (max-width: 640px)"));
  assert.match(mobile, /\.site-menus > \.site-context \{[^}]*overflow-y: auto;/);
  assert.match(mobile, /\.site-nav \.site-nav-pages, \.site-context \.context-links \{ overflow: visible; \}/);
});

test("main menu preserves link order and marks only the current page active", () => {
  const markup = shell({ project: {} }, "preview", "", "");
  const groups = [...markup.matchAll(/<section class="site-nav-group"[^>]*>([\s\S]*?)<\/section>/g)];
  const routes = groups.map(([, content]) => [...content.matchAll(/href="\?view=([^"]+)"/g)]
    .map(([, route]) => route));
  assert.deepEqual(routes, [
    ["build"],
    ["profiles", "features", "signatures", "dimensions", "lineage"],
    ["functions"],
    ["plan", "stages"],
    ["test", "cases"],
    ["run", "logs", "preview", "animation"],
  ]);
  assert.equal((markup.match(/aria-current="page"/g) || []).length, 1);
  assert.match(markup, /href="\?view=preview" aria-current="page"/);
});

test("icons and data type labels share neutral color and consistent typography", async () => {
  const [base, icons, spec] = await Promise.all([
    readFile(new URL("../css/base.css", root), "utf8"),
    readFile(new URL("../css/icons.css", root), "utf8"),
    readFile(new URL("../css/spec.css", root), "utf8"),
  ]);
  assert.match(base, /\.site-icon \{ color: inherit;/);
  assert.match(base, /\.context-links a\[aria-current="location"\] \{ color: var\(--color-selected\)/);
  assert.match(base, /\.site-subnav a\[aria-current="page"\] \{ color: var\(--color-selected\)/);
  assert.doesNotMatch(icons, /\.icon--/);
  assert.match(icons, /\.data-lineage-node \{[\s\S]*?--icon-color:/);
  assert.match(base, /\.ui-badge--green/);
  assert.match(base, /\.data-type-label \{[^}]*font: 12px\/1\.5 var\(--font-mono\)/);
  assert.match(base, /\.data-type-label-icon \{[^}]*width: 14px/);
  assert.doesNotMatch(spec, /profile-schema-type-icon|dimension-resolution-type-icon/);
});

test("bookmarks for the removed spec overview redirect to Features", () => {
  let replacement;
  const browser = {
    location: { href: "https://example.test/?view=spec#old-section" },
    history: { replaceState(state, title, url) { replacement = url; } },
  };
  const router = new Router(browser, () => {});
  assert.equal(router.currentView(), "features");
  assert.equal(replacement.searchParams.get("view"), "features");
  assert.equal(replacement.hash, "");
  router.dispose();
});

test("renamed view URLs canonicalize previous info and topology routes", () => {
  for (const [legacy, current] of [
    ["info", "run"],
    ["test-info", "test"],
    ["test-cases", "cases"],
    ["topology", "plan"],
  ]) {
    let replacement;
    const browser = {
      location: { href: `https://example.test/?view=${legacy}` },
      history: { replaceState(state, title, url) { replacement = url; } },
    };
    const router = new Router(browser, () => {});
    assert.equal(router.currentView(), current);
    assert.equal(replacement.searchParams.get("view"), current);
    router.dispose();
  }
});
