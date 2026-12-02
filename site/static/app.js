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
  const filterBtns = document.querySelectorAll("[data-filter]");
  const navFilterLinks = document.querySelectorAll("[data-nav-filter]");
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
        card.classList.add("in-view");
        visible += 1;
        if (card.classList.contains("card")) visibleGridCards += 1;
      }
    });
    if (grid) grid.classList.toggle("single-result", visibleGridCards === 1);
    if (emptyState) emptyState.classList.toggle("hidden", visible > 0);
  }

  function setCategory(cat) {
    activeCategory = cat || "all";
    filterBtns.forEach((b) => b.classList.toggle("active", b.getAttribute("data-filter") === activeCategory));
    applyFilters();
  }

  filterBtns.forEach((btn) => btn.addEventListener("click", () => setCategory(btn.getAttribute("data-filter"))));

  if (filterBtns.length > 0) {
    navFilterLinks.forEach((link) => {
      link.addEventListener("click", (e) => {
        const cat = link.getAttribute("data-nav-filter");
        if (cat) {
          e.preventDefault();
          setCategory(cat);
          const controls = document.querySelector(".controls");
          if (controls) controls.scrollIntoView({ behavior: "smooth", block: "start" });
        }
      });
    });
    const hash = (window.location.hash || "").replace("#", "");
    if (hash && ["ai-models", "ai-tools", "ai-agents", "trending-repos"].includes(hash)) {
      setCategory(hash);
    }
  }

  if (searchInput) searchInput.addEventListener("input", applyFilters);

  const densityBtn = document.getElementById("density-toggle");
  if (densityBtn && grid) {
    densityBtn.addEventListener("click", () => {
      const compact = grid.classList.toggle("compact-view");
      densityBtn.classList.toggle("active", compact);
      densityBtn.setAttribute("aria-pressed", String(compact));
      densityBtn.textContent = compact ? "Card View" : "Headlines Only";
    });
  }

  const copyLinkBtn = document.getElementById("copy-link-btn");
  if (copyLinkBtn) {
    copyLinkBtn.addEventListener("click", () => {
      const url = copyLinkBtn.getAttribute("data-url") || window.location.href;
      navigator.clipboard.writeText(url).then(() => {
        const orig = copyLinkBtn.textContent;
        copyLinkBtn.textContent = "Copied!";
        setTimeout(() => { copyLinkBtn.textContent = orig; }, 1600);
      });
    });
  }

  document.querySelectorAll(".copy-code-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const code = btn.closest(".code-box")?.querySelector("code")?.textContent || "";
      navigator.clipboard.writeText(code).then(() => {
        btn.textContent = "Copied!";
        setTimeout(() => { btn.textContent = "Copy"; }, 1600);
      });
    });
  });

  const els = document.querySelectorAll(".card, .featured-card, .newsletter-strip");
  if ("IntersectionObserver" in window) {
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in-view"); io.unobserve(e.target); } });
    }, { threshold: 0.08 });
    els.forEach((el) => { el.classList.add("reveal"); io.observe(el); });
  }
})();
