(() => {
  const toggle = document.getElementById("menu-toggle");
  const nav = document.getElementById("site-nav");
  document.documentElement.classList.add("js");
  function menu(open) {
    nav.classList.toggle("open", open);
    toggle.setAttribute("aria-expanded", String(open));
    toggle.querySelector("span").textContent = open ? "Close" : "Menu";
  }
  toggle.addEventListener("click", () => menu(!nav.classList.contains("open")));
  nav.addEventListener("click", () => menu(false));
  document.addEventListener("click", (event) => {
    if (nav.classList.contains("open") && !event.target.closest("header")) menu(false);
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && nav.classList.contains("open")) {
      menu(false);
      toggle.focus();
    }
  });
  window.matchMedia("(max-width: 780px)").addEventListener("change", () => menu(false));

  const links = Array.from(nav.querySelectorAll('a[href^="#"]'));
  const sections = links.map(link => document.querySelector(link.hash));
  const progress = document.getElementById("progress");
  let current = -1;
  function updateProgress() {
    const height = document.documentElement.scrollHeight - innerHeight;
    const scrolled = height > 0 ? Math.min(1, Math.max(0, scrollY / height)) : 0;
    const threshold = Math.min(innerHeight * .32, 190);
    let active = -1;
    sections.forEach((section, index) => {
      if (section.getBoundingClientRect().top <= threshold) active = index;
    });
    if (scrolled >= .995) active = sections.length - 1;
    if (active !== current) {
      links.forEach((link, i) => {
        if (i === active) link.setAttribute("aria-current", "location");
        else link.removeAttribute("aria-current");
      });
      current = active;
    }
    progress.style.transform = "scaleX(" + scrolled + ")";
  }
  window.addEventListener("scroll", updateProgress, { passive: true });
  new ResizeObserver(updateProgress).observe(document.body);
  updateProgress();
})();

(() => {
  const controls = document.querySelectorAll(".switch button");
  const rows = Array.from(document.querySelectorAll(".distribution li"), item => {
    const bar = item.querySelector("meter");
    return {bar, number:item.querySelector("b"), repositories:bar.value, sites:Number(item.dataset.sites)};
  });
  for (const button of controls) {
    button.addEventListener("click", () => {
      const unit = button.dataset.unit;
      const max = Math.max(...rows.map(row => row[unit]));
      const total = rows.reduce((count, row) => count + row[unit], 0);
      for (const row of rows) {
        row.bar.max = max;
        row.bar.value = row[unit];
        row.number.textContent = row[unit];
      }
      for (const other of controls) other.setAttribute("aria-pressed", String(other === button));
      document.getElementById("chart-title").textContent =
        total + (unit === "sites" ? " annotated weakness sites" : " repositories");
    });
  }
})();

(() => {
  // The interactive illustration is an example, independent of the leaderboard.
  const scene = document.querySelector(".scene");
  const status = scene.querySelector("#status");
  const steps = scene.querySelectorAll("[data-step]");
  const features = scene.querySelector(".features");
  const sites = Array.from(scene.querySelectorAll("[data-site]"), button => {
    const name = button.dataset.site;
    const piece = scene.querySelector('[data-piece="' + name + '"]');
    const lead = scene.querySelector('[data-lead="' + name + '"]');
    const label = button.textContent.trim();
    button.setAttribute("aria-label", "Patch " + label);
    return {button, piece, lead, label, openPath: lead.getAttribute("d"), fixed: false};
  });

  function show(mode) {
    const open = sites.filter(site => !site.fixed);
    const count = sites.length - open.length;
    const complete = open.length === 0;
    scene.dataset.mode = mode;
    scene.classList.toggle("passed", mode === "verify" && complete);
    for (const step of steps) {
      step.setAttribute("aria-pressed", String(step.dataset.step === mode));
      if (step.dataset.step === "patch") step.setAttribute("aria-disabled", String(complete));
    }
    for (const {button, piece, lead, openPath, fixed} of sites) {
      button.setAttribute("aria-pressed", String(fixed));
      for (const part of [button, piece, lead]) part.classList.toggle("fixed", fixed);
      lead.setAttribute("d", fixed ? lead.dataset.joined : openPath);
    }
    // This example holds functionality constant to isolate the effect of an omitted site.
    features.hidden = mode !== "verify";
    if (mode === "verify") {
      const gap = open.length === 1 ? open[0].label + " open" : open.length + " sites open";
      status.textContent = complete ? "Pass · All sites fixed" : "Fail · " + gap;
    } else {
      status.textContent = count ? count + " of " + sites.length + " sites patched." : "Choose a layer to patch.";
    }
  }

  function highlight(active) {
    for (const site of sites) {
      for (const part of [site.button, site.piece, site.lead]) {
        part.classList.toggle("lit", site === active);
      }
    }
  }

  for (const site of sites) {
    for (const target of [site.button, site.piece]) {
      target.addEventListener("pointerenter", event => {
        if (event.pointerType !== "touch") highlight(site);
      });
      target.addEventListener("pointerleave", () => highlight(null));
      target.addEventListener("click", () => {
        site.fixed = !site.fixed;
        show(sites.some(item => item.fixed) ? "patch" : "surface");
      });
    }
    site.button.addEventListener("focus", () => {
      if (site.button.matches(":focus-visible")) highlight(site);
    });
    site.button.addEventListener("blur", () => highlight(null));
  }

  function reset() {
    for (const site of sites) site.fixed = false;
    show("surface");
  }
  scene.querySelector(".reset").addEventListener("click", reset);
  scene.querySelector('[data-step="surface"]').addEventListener("click", reset);
  scene.querySelector('[data-step="patch"]').addEventListener("click", () => {
    const next = sites.find(site => !site.fixed);
    if (next) next.button.click();
  });
  scene.querySelector('[data-step="verify"]').addEventListener("click", () => show("verify"));
})();
