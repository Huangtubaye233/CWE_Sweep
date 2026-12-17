(() => {
  const toggle = document.getElementById("menu-toggle");
  const nav = document.getElementById("site-nav");
  document.documentElement.classList.add("js");
  function menu(open) {
    nav.classList.toggle("open", open);
    toggle.setAttribute("aria-expanded", String(open));
    toggle.textContent = open ? "Close" : "Menu";
  }
  toggle.addEventListener("click", () => menu(!nav.classList.contains("open")));
  nav.addEventListener("click", () => menu(false));
  document.addEventListener("click", (event) => {
    if (!event.target.closest("header")) menu(false);
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && nav.classList.contains("open")) {
      menu(false);
      toggle.focus();
    }
  });
  window.matchMedia("(max-width: 780px)").addEventListener("change", () => menu(false));

  const progress = document.getElementById("progress");
  function updateProgress() {
    const height = document.documentElement.scrollHeight - innerHeight;
    const scrolled = height > 0 ? Math.min(1, Math.max(0, scrollY / height)) : 0;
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
