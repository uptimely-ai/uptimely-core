const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const test = require("node:test");
const { pathToFileURL } = require("node:url");
const { BrowserHarness } = require("./helpers/browser.cjs");

const output = process.env.UPTIMELY_STATIC_EXPORT_DIR;

test("published Explorer loads actual build, run, and test data without live APIs", {
  skip: !output,
}, async () => {
  const root = path.resolve(output);
  const configSource = await fs.readFile(path.join(root, "config.js"), "utf8");
  const match = configSource.match(/^window\.UTIMELY_EXPLORER_CONFIG = Object\.freeze\((.*)\);\s*$/s);
  assert.ok(match, "Missing static Explorer configuration");
  const configuration = JSON.parse(match[1]);
  const moduleUrl = pathToFileURL(path.join(root, "js/application/explorer_application.js"));
  const { Explorer } = await import(moduleUrl.href);
  const app = new BrowserHarness({ data: null, dataUrl: "./data/build.json" });
  app.browser.UTIMELY_EXPLORER_CONFIG = configuration;
  app.browser.document.querySelectorAll = () => [];
  app.browser.fetch = async (url, options) => {
    assert.equal(options.cache, "no-store");
    const request = new URL(url, app.location.href);
    assert.equal(request.origin, app.location.origin);
    assert.ok(request.pathname.startsWith("/docs/explorer/data/"), request.href);
    const file = path.resolve(root, decodeURIComponent(request.pathname.slice("/docs/explorer/".length)));
    assert.ok(!path.relative(root, file).startsWith(".."));
    app.fetched.push([url, options.cache]);
    return new Response(await fs.readFile(file), {
      headers: { "content-type": "application/json" },
    });
  };
  app.explorer = new Explorer(app.browser, app.initializers);
  await app.explorer.start();
  assert.equal(app.explorer.views.activeView, "home");
  assert.match(app.body.innerHTML, /Data center cooling pump analytics/);

  for (const view of ["build", "features", "functions", "plan", "run", "logs", "preview", "test", "cases"]) {
    app.browser.history.pushState(null, "", `?view=${view}`);
    await app.explorer.navigate();
    assert.equal(app.explorer.views.activeView, view, `${view}: ${JSON.stringify(app.errors)}`);
  }
  for (const section of ["build", "spec", "plan", "code", "runtime", "run", "test"]) {
    assert.ok(app.fetched.some(([url]) => url === `./data/${section}.json`), section);
  }
  assert.ok(app.fetched.some(([url]) => url.startsWith("./data/test/cases/")));
  const run = JSON.parse(await fs.readFile(path.join(root, "data/run.json"), "utf8"));
  const report = JSON.parse(await fs.readFile(path.join(root, "data/test.json"), "utf8"));
  assert.equal(run.run.status, "succeeded");
  assert.equal(report.status, "passed");
  assert.ok(report.cases.length);
  assert.deepEqual(app.errors, []);
  app.explorer.dispose();
});
