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
  const field = document.querySelector(".field");
  const button = document.getElementById("replay");
  const motion = matchMedia("(prefers-reduced-motion: no-preference)");
  function scan() {
    if (!motion.matches) return;
    field.classList.remove("scanning");
    void field.offsetWidth;
    field.classList.add("scanning");
  }
  button.addEventListener("click", scan);
  field.addEventListener("animationend", (event) => {
    if (event.animationName === "sweep") field.classList.remove("scanning");
  });
  motion.addEventListener("change", () => field.classList.remove("scanning"));
  const terrain = field.querySelector("img");
  if (terrain.complete) scan();
  else terrain.addEventListener("load", scan, { once: true });
})();
