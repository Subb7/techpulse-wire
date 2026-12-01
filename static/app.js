(function () {
  const root = document.documentElement;
  const savedTheme = localStorage.getItem("tpw-theme") || "dark";
  root.setAttribute("data-theme", savedTheme);
  const themeBtn = document.getElementById("theme-toggle");
  if (themeBtn) {
    const syncLabel = () => { themeBtn.textContent = root.getAttribute("data-theme") === "light" ? "Dark Mode" : "Light Mode"; };
    syncLabel();
    themeBtn.addEventListener("click", () => {
      const next = root.getAttribute("data-theme") === "light" ? "dark" : "light";
      root.setAttribute("data-theme", next); localStorage.setItem("tpw-theme", next); syncLabel();
    });
  }
  const bar = document.getElementById("progress-bar");
  if (bar) {
    window.addEventListener("scroll", () => {
      const h = document.documentElement.scrollHeight - window.innerHeight;
      bar.style.width = h > 0 ? Math.min(100, (window.scrollY / h) * 100) + "%" : "0%";
    }, { passive: true });
  }
  const tldrBtn = document.getElementById("tldr-toggle");
  let showTelugu = true;
  if (tldrBtn) {
    tldrBtn.addEventListener("click", () => {
      showTelugu = !showTelugu;
      tldrBtn.classList.toggle("active", showTelugu);
      tldrBtn.textContent = showTelugu ? "Telugu TL;DR: ON" : "Telugu TL;DR: OFF";
      document.querySelectorAll(".tldr-box").forEach((el) => el.classList.toggle("hidden", !showTelugu));
    });
  }
  const filterBtns = document.querySelectorAll("[data-filter]");
  const searchInput = document.getElementById("search-input");
  const grid = document.getElementById("articles-grid");
  const cards = document.querySelectorAll(".filterable-story");
  const emptyState = document.getElementById("empty-state");
  let activeCategory = "all";
  function applyFilters() {
    const q = (searchInput ? searchInput.value : "").trim().toLowerCase();
    let visible = 0;
    let visibleGridCards = 0;
    cards.forEach((card) => {
      const cat = card.getAttribute("data-category") || "";
      const text = (card.textContent || "").toLowerCase();
      const show = (activeCategory === "all" || cat === activeCategory) && (!q || text.includes(q));
      card.classList.toggle("hidden", !show);
      if (show) {
        visible += 1;
        if (card.classList.contains("card")) visibleGridCards += 1;
      }
    });
    if (grid) grid.classList.toggle("single-result", visibleGridCards === 1);
    if (emptyState) emptyState.classList.toggle("hidden", visible > 0);
  }
  filterBtns.forEach((btn) => btn.addEventListener("click", () => {
    activeCategory = btn.getAttribute("data-filter") || "all";
    filterBtns.forEach((b) => b.classList.toggle("active", b === btn));
    applyFilters();
  }));
  if (searchInput) searchInput.addEventListener("input", applyFilters);
  const els = document.querySelectorAll(".card, .featured-card, .newsletter-strip");
  if ("IntersectionObserver" in window) {
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in-view"); io.unobserve(e.target); } });
    }, { threshold: 0.08 });
    els.forEach((el) => { el.classList.add("reveal"); io.observe(el); });
  }
})();
