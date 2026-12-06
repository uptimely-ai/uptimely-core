import { AssetLoader } from "./asset_loader.js";
import { Router } from "./history_router.js";
import { getView, ViewController } from "./view_controller.js";

const FORMAT_VERSION = 5;

const PLAN_VIEWS = new Set(["build", "features", "profiles", "stages", "plan", "animation", "run"]);

export async function loadExplorerData(configuration, fetchData, view) {
  const sections = ["build", "spec"];
  if (PLAN_VIEWS.has(view)) sections.push("plan");
  if (view === "functions") sections.push("code");
  if (view === "build") sections.push("runtime");
  const entries = await Promise.all(sections.map(async section => {
    const url = configuration?.buildUrls?.[section];
    if (typeof url !== "string") throw new Error(`Explorer ${section} URL is not configured.`);
    const response = await fetchData(url, { cache: "no-store" });
    if (!response.ok) {
      throw new Error(`Could not load Explorer ${section} (HTTP ${response.status}). Build the project with "uptimely build" and refresh this page.`);
    }
    return [section, await response.json()];
  }));
  const parts = Object.fromEntries(entries);
  const overview = parts.build;
  const spec = parts.spec;
  if (!overview || overview.format_version !== FORMAT_VERSION || !overview.project || !overview.build
      || !overview.scope || !spec?.catalogs?.configuration || !spec.catalogs.summary || !spec.graphs
      || (sections.includes("plan") && (!parts.plan?.plan || !parts.plan.graphs || !Array.isArray(parts.plan.stages)
        || !Array.isArray(parts.plan.animation?.stages)))
      || (sections.includes("code") && (!parts.code?.functions || !parts.code.function_groups))
      || (sections.includes("runtime") && typeof parts.runtime?.language !== "string")) {
    throw new Error('Explorer data is missing or uses an unsupported format. Rebuild with "uptimely build".');
  }
  const catalogs = { ...spec.catalogs };
  if (parts.code) {
    catalogs.configuration = { ...catalogs.configuration, functions: parts.code.functions };
    catalogs.function_groups = parts.code.function_groups;
  }
  return {
    ...overview, ...spec, ...(parts.plan || {}), catalogs,
    graphs: { ...spec.graphs, ...(parts.plan?.graphs || {}) },
    runtime: parts.runtime,
  };
}

export class Explorer {
  constructor(browser, initializers) {
    this.browser = browser;
    this.assets = new AssetLoader(browser.document);
    this.router = new Router(browser, () => this.navigate());
    this.initializers = initializers;
    this.views = null;
    this.navigation = 0;
  }

  async start() {
    const version = ++this.navigation;
    try {
      getView(this.router.currentView());
      this.views = new ViewController(this.browser, null, this.initializers);
      this.router.start();
      await this.navigate();
    } catch (error) {
      if (version === this.navigation) this.showError(error);
    }
  }

  async navigate() {
    const version = ++this.navigation;
    try {
      const name = this.router.currentView();
      const view = getView(name);
      if (name === this.views.activeView) {
        this.views.update();
        return;
      }
      const stylesheets = await this.assets.prepare(view);
      // Ignore dependencies that finish after a newer navigation request.
      if (version !== this.navigation) return;
      const fetchData = this.browser.fetch.bind(this.browser);
      const [data, pageData] = await Promise.all([
        loadExplorerData(this.browser.UTIMELY_EXPLORER_CONFIG, fetchData, name),
        view.load ? view.load(fetchData, this.browser.UTIMELY_EXPLORER_CONFIG) : null,
      ]);
      if (version !== this.navigation) return;
      this.views.data = data;
      this.views.mount(name, view, () => this.assets.activate(stylesheets), pageData);
    } catch (error) {
      if (version === this.navigation) this.showError(error);
    }
  }

  showError(error) {
    this.browser.console.error("Unable to display Explorer", error);
    const { document } = this.browser;
    const loading = document.getElementById("load-status");
    if (loading) loading.hidden = true;
    let status = document.getElementById("error-status");
    if (!status) {
      status = document.createElement("div");
      status.id = "error-status";
      status.className = "explorer-error";
      status.setAttribute("role", "alert");
      (document.getElementById("content") || document.body).prepend(status);
    }
    status.hidden = false;
    status.textContent = error.message;
  }

  dispose() {
    this.navigation++;
    this.router.dispose();
    this.views?.dispose();
  }
}
