(() => {
  "use strict";

  const main = document.querySelector(".main-content");
  if (!main) return;

  const elements = {
    kpi: main.querySelector(".kpi-grid"),
    overview: main.querySelector(".overview-grid"),
    fleet: main.querySelector(".fleet-overview"),
    attention: main.querySelector(".attention-panel"),
    trend: main.querySelector(".failure-trend"),
    vehicles: main.querySelector("#vehicles"),
    alerts: main.querySelector("#alertHistoryReport"),
    history: main.querySelector("#historicalReport"),
    startup: main.querySelector("#startupReport"),
    footer: main.querySelector(".page-footer")
  };

  if (Object.values(elements).some((element) => !element)) {
    console.error("Fleet navigation: required page elements are missing.");
    return;
  }

  const breadcrumb = main.querySelector(".breadcrumb");
  const heading = main.querySelector("h1");
  const subtitle = main.querySelector(".page-subtitle");

  function createPage(id, className, title, description, content) {
    const page = document.createElement("section");
    page.className = "fleet-page " + className;
    page.dataset.page = id;
    page.hidden = true;
    page.setAttribute("aria-label", title);

    content.forEach((element) => page.appendChild(element));
    main.insertBefore(page, elements.footer);

    return { page, title, description };
  }

  // نمودار از پنل وضعیت جدا می‌شود؛ شناسه canvas و سایر عناصر حفظ می‌شوند.
  const pages = {
    "fleet-dashboard": createPage(
      "fleet-dashboard",
      "fleet-dashboard-page",
      "داشبورد ناوگان",
      "وضعیت کلی ناوگان، خودروهای نیازمند بررسی و نمودارهای عملکرد",
      [elements.kpi, elements.overview]
    ),
    "vehicles": createPage(
      "vehicles",
      "vehicles-page",
      "فهرست خودروها",
      "جستجو و مشاهده وضعیت خودروهای ثبت‌شده",
      [elements.vehicles]
    ),
    "alerts": createPage(
      "alerts",
      "alerts-page",
      "هشدارها",
      "سوابق هشدارهای ثبت‌شده در سامانه",
      [elements.alerts]
    ),
    "equipment-history": createPage(
      "equipment-history",
      "equipment-history-page",
      "تاریخچه تجهیزات",
      "تاریخچه وضعیت تجهیزات خودروها",
      [elements.history]
    ),
    "startup": createPage(
      "startup",
      "startup-page",
      "راه‌اندازی",
      "گزارش زمان‌های راه‌اندازی روترها",
      [elements.startup]
    )
  };


  const nav = document.querySelector(".fleet-navigation");
  if (!nav) return;

  const shell = document.querySelector(".app-shell");
  const sidebarToggle = document.getElementById("sidebarToggle");
  const mobileSidebar = window.matchMedia("(max-width: 800px)");

  // دسکتاپ همیشه باز؛ موبایل در شروع بسته
  let sidebarCollapsed = mobileSidebar.matches;

  function updateSidebar() {
    if (!shell) return;

    if (!mobileSidebar.matches) {
      sidebarCollapsed = false;
    }

    shell.classList.toggle("sidebar-collapsed", sidebarCollapsed);

    if (sidebarToggle) {
      sidebarToggle.setAttribute(
        "aria-expanded",
        sidebarCollapsed ? "false" : "true"
      );
    }
  }

  if (sidebarToggle) {
    sidebarToggle.addEventListener("click", () => {
      if (!mobileSidebar.matches) return;

      sidebarCollapsed = !sidebarCollapsed;
      updateSidebar();
    });
  }

  mobileSidebar.addEventListener("change", () => {
    sidebarCollapsed = mobileSidebar.matches;
    updateSidebar();
  });

  updateSidebar();

  function showPage(id) {
    const selected = pages[id];
    if (!selected) return;

    Object.entries(pages).forEach(([pageId, item]) => {
      item.page.hidden = pageId !== id;
    });

    nav.querySelectorAll(".nav-link[data-page]").forEach((button) => {
      const active = button.dataset.page === id;
      button.classList.toggle("active", active);
      button.setAttribute("aria-current", active ? "page" : "false");
    });

    const activeLink = nav.querySelector(
      '.nav-link[data-page="' + id + '"]'
    );

    if (activeLink) {
      const group = activeLink.closest(".nav-group");
      if (group) {
        const submenu = group.querySelector(".nav-submenu");
        const toggle = group.querySelector(".nav-group-toggle");
        if (submenu && toggle) {
          toggle.setAttribute("aria-expanded", "true");
          submenu.hidden = false;
        }
      }
    }

    if (heading) heading.textContent = selected.title;
    if (subtitle) subtitle.textContent = selected.description;
    if (breadcrumb) {
      breadcrumb.textContent = "مدیریت ناوگان / " + selected.title;
    }

    document.title = "Fleet Monitor - " + selected.title;
  }

  nav.addEventListener("click", (event) => {
    const link = event.target.closest(".nav-link[data-page]");
    if (link) {
      showPage(link.dataset.page);

      if (mobileSidebar.matches) {
        sidebarCollapsed = true;
        updateSidebar();
      }

      return;
    }

    const toggle = event.target.closest(".nav-group-toggle");
    if (!toggle) return;

    if (mobileSidebar.matches && sidebarCollapsed) {
      sidebarCollapsed = false;
      updateSidebar();
      return;
    }

    const expanded = toggle.getAttribute("aria-expanded") === "true";
    const submenuId = toggle.getAttribute("aria-controls");
    const submenu = submenuId ? document.getElementById(submenuId) : null;

    toggle.setAttribute("aria-expanded", expanded ? "false" : "true");
    if (submenu) submenu.hidden = expanded;
  });

  showPage("fleet-dashboard");
})();
