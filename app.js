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
  const board = document.querySelector(".minefield");
  const scene = board.parentElement;
  const cells = Array.from(board.querySelectorAll(".cell"), element => {
    const [col, row] = Array.from(element.dataset.at, Number);
    const {e: x, f: y} = element.transform.baseVal.getItem(0).matrix;
    return {element, col, row, x, y, flag: element.classList.contains("marked")};
  });

  const row = board.querySelector(".row");
  const column = board.querySelector(".column");
  let current = null;
  function reveal(active) {
    if (active === current) return;
    current = active;
    scene.classList.toggle("inspecting", !!active);
    if (active) {
      const i = active.row + .5;
      const j = active.col + .5;
      row.setAttribute("transform", `translate(${78 + 38*i} ${255 + 29*i})`);
      column.setAttribute("transform", `translate(${78 + 50*j} ${255 - 22*j})`);
    }
    for (const cell of cells) {
      const aligned = active && (cell.col === active.col || cell.row === active.row);
      cell.element.classList.toggle("aligned", !!aligned);
      const nearby = active && Math.abs(cell.col - active.col) <= 1 && Math.abs(cell.row - active.row) <= 1;
      cell.element.classList.toggle("focus", active === cell);
      cell.element.classList.toggle("near", !!nearby && active !== cell);
    }
  }

  // Map to the drawing, not the animated faces. Include the upright flag in the hit area.
  function locate(event) {
    const p = new DOMPoint(event.clientX, event.clientY).matrixTransform(board.getScreenCTM().inverse());
    let nearest = null;
    let distance = 1.6;
    for (const cell of cells) {
      const dx = p.x - cell.x;
      const dy = p.y - cell.y;
      if (cell.flag && ((Math.abs(dx) < 5 && dy > -104 && dy < 0) ||
          (dx >= 0 && dx <= 51 && dy > -101 + dx/3 && dy < -61 - dx*.45))) {
        return cell;
      }
      // Inverse of the two cell directions (50, -22) and (38, 29).
      const d = Math.max(Math.abs(29*dx - 38*dy), Math.abs(22*dx + 50*dy)) / 1143;
      if (d < distance) {
        distance = d;
        nearest = cell;
      }
    }
    return nearest;
  }

  let frame = 0;
  let pointer;
  function inspect(event) {
    if (event.pointerType === "touch") return;
    if (observer) stopPreview();
    pointer = event;
    if (!frame) frame = requestAnimationFrame(() => {
      frame = 0;
      reveal(locate(pointer));
    });
  }
  function clear() {
    cancelAnimationFrame(frame);
    frame = 0;
    pointer = null;
    reveal(null);
  }
  board.addEventListener("pointerenter", inspect, {passive:true});
  board.addEventListener("pointermove", inspect, {passive:true});
  board.addEventListener("pointerleave", clear);
  board.addEventListener("pointercancel", clear);
  window.addEventListener("blur", clear);
  window.addEventListener("resize", clear);
  window.addEventListener("scroll", () => {
    if (pointer) clear();
  }, {passive:true});

  // Give touch-only screens one short preview without taking over any scroll gestures.
  const preview = matchMedia("(hover:none) and (prefers-reduced-motion:no-preference)");
  let timer;
  let observer;
  function stopPreview() {
    observer?.disconnect();
    observer = null;
    clearTimeout(timer);
  }
  if (preview.matches && "IntersectionObserver" in window) {
    observer = new IntersectionObserver(([entry]) => {
      if (!observer || entry.intersectionRatio < .35) return;
      observer?.disconnect();
      const path = ["23", "33", "43", "53", "63"];
      function next() {
        const key = path.shift();
        reveal(cells.find(cell => cell.element.dataset.at === key) || null);
        if (key) timer = setTimeout(next, 490);
      }
      timer = setTimeout(next, 650);
    }, {threshold:.35});
    observer.observe(board);
    preview.addEventListener("change", () => {
      stopPreview();
      clear();
    });
  }
})();
