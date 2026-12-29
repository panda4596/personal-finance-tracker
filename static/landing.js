(() => {
  const root = document.documentElement;
  const toggleBtn = document.getElementById("themeToggle");
  const label = document.getElementById("themeLabel");
  const storageKey = "panda_landing_theme";

  function applyTheme(theme) {
    root.setAttribute("data-theme", theme);
    if (label) label.textContent = theme === "dark" ? "Light" : "Dark";
    try { localStorage.setItem(storageKey, theme); } catch (_) {}
  }

  const saved = (() => {
    try { return localStorage.getItem(storageKey); } catch (_) { return null; }
  })();
  applyTheme(saved === "light" ? "light" : "dark");

  toggleBtn?.addEventListener("click", () => {
    const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
    applyTheme(next);
  });

  // Reveal on scroll
  const reveals = document.querySelectorAll(".reveal");
  if ("IntersectionObserver" in window) {
    const io = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
          io.unobserve(entry.target);
        }
      });
    }, { threshold: 0.12 });
    reveals.forEach((el) => io.observe(el));
  } else {
    reveals.forEach((el) => el.classList.add("is-visible"));
  }

  // Subtle tilt on desktop preview card
  const tiltCard = document.querySelector("[data-tilt]");
  if (tiltCard && window.matchMedia("(pointer: fine)").matches) {
    tiltCard.addEventListener("mousemove", (e) => {
      const r = tiltCard.getBoundingClientRect();
      const rx = ((e.clientY - r.top) / r.height - 0.5) * -5;
      const ry = ((e.clientX - r.left) / r.width - 0.5) * 6;
      tiltCard.style.transform = `perspective(900px) rotateX(${rx.toFixed(2)}deg) rotateY(${ry.toFixed(2)}deg)`;
    });
    tiltCard.addEventListener("mouseleave", () => {
      tiltCard.style.transform = "";
    });
  }
})();