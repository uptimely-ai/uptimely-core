function activateProfileTab(tab) {
  const tablist = tab.closest('[role="tablist"]');
  const tabs = [...tablist.querySelectorAll('[role="tab"]')];
  for (const candidate of tabs) {
    const panelId = candidate.getAttribute("aria-controls");
    const panel = document.getElementById(panelId);
    if (!panel) throw new Error(`Profile tab panel not found: ${panelId}`);
    const selected = candidate === tab;
    candidate.setAttribute("aria-selected", String(selected));
    candidate.tabIndex = selected ? 0 : -1;
    panel.hidden = !selected;
  }
}

function initializeProfileTabs(signal) {
  const tablists = [...document.querySelectorAll("[data-profile-tabs]")];
  tablists.forEach(tablist => {
    const tabs = [...tablist.querySelectorAll('[role="tab"]')];
    tablist.addEventListener("click", event => {
      const tab = event.target.closest('[role="tab"]');
      if (tab && tablist.contains(tab)) activateProfileTab(tab);
    }, { signal });
    tablist.addEventListener("keydown", event => {
      const current = tabs.indexOf(event.target.closest('[role="tab"]'));
      if (current < 0) return;
      const next = {
        ArrowRight: (current + 1) % tabs.length,
        ArrowLeft: (current - 1 + tabs.length) % tabs.length,
        Home: 0,
        End: tabs.length - 1,
      }[event.key];
      if (next === undefined) return;
      event.preventDefault();
      activateProfileTab(tabs[next]);
      tabs[next].focus();
    }, { signal });
  });

  return target => {
    const panel = target?.closest?.("[data-profile-tab-panel]");
    if (!panel) return;
    const tablist = panel.closest("[data-profile-tabs]")?.querySelector('[role="tablist"]');
    const tab = [...(tablist?.querySelectorAll('[role="tab"]') || [])]
      .find(candidate => candidate.getAttribute("aria-controls") === panel.id);
    if (!tab) throw new Error(`Profile tab not found for panel: ${panel.id}`);
    activateProfileTab(tab);
  };
}

export function initializeCatalog(signal) {
  const catalogPanel = document.getElementById("catalog-context");
  const catalogItems = [...document.querySelectorAll("main [data-context-item]")];
  const resolutionCards = [...document.querySelectorAll(
    ".dimension-resolution-tree li > .dimension-resolution-card")];
  const catalogGroups = [...document.querySelectorAll("main [data-function-group]")];
  const catalogLinks = [...catalogPanel.querySelectorAll('a[href^="#"]')];
  const catalogNavigationLinks = [...document.querySelectorAll(
    '#catalog-context a[href^="#"], main a[href^="#"]')];
  const catalogTitle = document.querySelector("main h1 span");
  const catalogSectionTitle = catalogTitle.textContent;
  const catalogDocumentTitle = document.title;
  const catalogHeading = document.querySelector("main h1");
  const functionCategoryBadge = document.createElement("span");
  const catalogIcon = catalogHeading.querySelector("[data-lucide]").cloneNode(true);
  const catalogSectionCount = document.querySelector("[data-section-count]");
  const catalogDescription = document.querySelector("[data-section-description]");
  const catalogSectionDescription = catalogDescription?.textContent;
  const activateProfileTabForTarget = initializeProfileTabs(signal);
  catalogHeading.setAttribute("tabindex", "-1");
  if (catalogPanel.dataset.contextLabel === "functions") {
    functionCategoryBadge.className = "function-category-badge";
    functionCategoryBadge.hidden = true;
    catalogHeading.parentElement.append(functionCategoryBadge);
  }
  history.scrollRestoration = "manual";
  let scrollFrame;
  signal.addEventListener("abort", () => cancelAnimationFrame(scrollFrame), { once: true });

  function showCatalogTop() {
    window.scrollTo({ top: 0, left: 0, behavior: "instant" });
  }

  function selectCatalogItem(hash = location.hash) {
    if (!catalogItems.length) return;
    const target = document.getElementById(decodeURIComponent(hash.slice(1)));
    const selected = catalogItems.find(item => item === target || item.contains(target) || target?.contains(item))
      || document.getElementById(decodeURIComponent(catalogLinks[0].hash.slice(1)));
    activateProfileTabForTarget(target);
    const isOverview = selected.id === "overview";
    if (catalogPanel.dataset.contextLabel === "functions") {
      functionCategoryBadge.textContent = isOverview ? "" : selected.dataset.functionCategory || "";
      functionCategoryBadge.hidden = !functionCategoryBadge.textContent;
    }
    const dimensionLabel = document.querySelector("[data-dimension-label]");
    if (dimensionLabel) dimensionLabel.hidden = isOverview;
    if (catalogSectionCount) {
      catalogSectionCount.hidden = !isOverview;
    }
    const itemHeading = selected.querySelector("h2, h3");
    const title = isOverview ? catalogSectionTitle : itemHeading.textContent.trim();
    catalogTitle.textContent = title;
    if (catalogPanel.dataset.contextLabel === "features") {
      const selectedIcon = isOverview ? catalogIcon : itemHeading.querySelector("[data-lucide]");
      const headingIcon = catalogHeading.querySelector("[data-lucide]");
      if (selectedIcon) {
        const icon = selectedIcon.cloneNode(true);
        icon.setAttribute("class", "title-icon");
        headingIcon.replaceWith(icon);
      } else {
        headingIcon.replaceWith(catalogIcon.cloneNode(true));
      }
      if (!isOverview) {
        catalogHeading.setAttribute("title", itemHeading.querySelector(".typed-name").title);
      } else {
        catalogHeading.removeAttribute("title");
      }
    }
    if (["functions", "features", "dimensions", "profiles"].includes(catalogPanel.dataset.contextLabel) && catalogDescription) {
      const descriptionSelector = {
        functions: "[data-function-description]",
        features: "[data-feature-description]",
        dimensions: "[data-dimension-description]",
        profiles: "[data-profile-description]",
      }[catalogPanel.dataset.contextLabel];
      const description = selected.querySelector(descriptionSelector);
      catalogDescription.textContent = isOverview
        ? catalogSectionDescription : description?.textContent || "";
      catalogDescription.hidden = !catalogDescription.textContent.trim();
      if (description && !isOverview) description.hidden = true;
    }
    document.title = isOverview ? catalogDocumentTitle : `${title} · ${catalogSectionTitle}`;
    catalogItems.forEach(item => {
      const heading = item.querySelector("h2, h3");
      if (heading) heading.hidden = item === selected && !isOverview;
    });
    catalogItems.forEach(item => { item.hidden = item !== selected; });
    catalogGroups.forEach(group => { group.hidden = !group.contains(selected); });
    resolutionCards.forEach(card => {
      card.classList.toggle("dimension-resolution-selected", card.parentElement === target);
    });
    const usageList = selected.querySelector("[data-dimension-usage-list]");
    if (usageList) {
      const resolutionId = target?.dataset.resolutionId;
      const usages = [...usageList.querySelectorAll("[data-dimension-profile-usage]")];
      usages.forEach(usage => {
        const resolutions = [...usage.querySelectorAll("[data-usage-resolution]")];
        resolutions.forEach(resolution => {
          resolution.hidden = resolutionId !== undefined
            && resolution.dataset.usageResolution !== resolutionId;
        });
        usage.hidden = resolutions.every(resolution => resolution.hidden);
      });
      usageList.hidden = usages.every(usage => usage.hidden);
      selected.querySelector("[data-dimension-usage-empty]").hidden = !usageList.hidden;
    }
    const activeTarget = target && selected.contains(target) && catalogLinks.some(
      link => decodeURIComponent(link.hash.slice(1)) === target.id) ? target : selected;
    catalogLinks.forEach(candidate => {
      if (decodeURIComponent(candidate.hash.slice(1)) === activeTarget.id) {
        candidate.setAttribute("aria-current", "location");
      } else {
        candidate.removeAttribute("aria-current");
      }
    });
    cancelAnimationFrame(scrollFrame);
    if (target && target !== selected && selected.contains(target)) {
      scrollFrame = requestAnimationFrame(() => target.scrollIntoView({ block: "start" }));
    } else {
      showCatalogTop();
      scrollFrame = requestAnimationFrame(showCatalogTop);
    }
  }

  selectCatalogItem();
  catalogNavigationLinks.forEach(link => {
    link.addEventListener("click", event => {
      if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      if (location.hash !== link.hash) history.pushState(null, "", link.hash);
      selectCatalogItem(link.hash);
      catalogHeading.focus({ preventScroll: true });
    });
  });
  return { update: () => selectCatalogItem() };
}
