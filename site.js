const root = document.documentElement;
const themeButton = document.querySelector("[data-theme-toggle]");
const menuButton = document.querySelector(".menu-toggle");
const mainNav = document.querySelector(".main-nav");
const backToTop = document.querySelector("[data-back-to-top]");

document.querySelectorAll(".js-year").forEach((element) => {
  element.textContent = new Date().getFullYear();
});

function readTheme() {
  try {
    const savedTheme = localStorage.getItem("janora-theme");
    if (savedTheme === "light" || savedTheme === "dark") return savedTheme;
  } catch {
    return "light";
  }
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function setTheme(theme) {
  root.dataset.theme = theme;
  if (!themeButton) return;
  const isDark = theme === "dark";
  themeButton.setAttribute("aria-label", `Switch to ${isDark ? "light" : "dark"} theme`);
  const label = themeButton.querySelector(".theme-label");
  if (label) label.textContent = isDark ? "Light" : "Dark";
  try {
    localStorage.setItem("janora-theme", theme);
  } catch {
    // Theme switching remains available for this page when storage is disabled.
  }
}

setTheme(readTheme());

themeButton?.addEventListener("click", () => {
  setTheme(root.dataset.theme === "dark" ? "light" : "dark");
});

menuButton?.addEventListener("click", () => {
  const isOpen = menuButton.getAttribute("aria-expanded") === "true";
  menuButton.setAttribute("aria-expanded", String(!isOpen));
  menuButton.setAttribute("aria-label", isOpen ? "Open navigation" : "Close navigation");
  mainNav?.classList.toggle("is-open", !isOpen);
});

mainNav?.querySelectorAll("a").forEach((link) => {
  link.addEventListener("click", () => {
    menuButton?.setAttribute("aria-expanded", "false");
    menuButton?.setAttribute("aria-label", "Open navigation");
    mainNav.classList.remove("is-open");
  });
});

function updateBackToTop() {
  backToTop?.classList.toggle("is-visible", window.scrollY > 420);
}

window.addEventListener("scroll", updateBackToTop, { passive: true });
updateBackToTop();
backToTop?.addEventListener("click", () => {
  window.scrollTo({ top: 0, behavior: "smooth" });
});
