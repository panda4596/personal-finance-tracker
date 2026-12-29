document.addEventListener("DOMContentLoaded", () => {
  const bgText = document.getElementById("parallax-404");
  const mascot = document.getElementById("mascot");
  const pupils = document.querySelectorAll(".pupil");
  const backBtn = document.getElementById("back-btn");

  // 1. Subtle 3D Mouse Parallax Effect (Desktop)
  document.addEventListener("mousemove", (e) => {
    const x = (window.innerWidth / 2 - e.clientX) / 35;
    const y = (window.innerHeight / 2 - e.clientY) / 35;

    if (bgText) {
      bgText.style.transform = `translate(${x * 0.6}px, ${y * 0.6}px)`;
    }
    if (mascot) {
      mascot.style.transform = `translate(${-x}px, ${-y}px)`;
    }

    // Optional eye tracking if custom pupils are enabled
    pupils.forEach((pupil) => {
      const rect = pupil.parentElement.getBoundingClientRect();
      const eyeX = rect.left + rect.width / 2;
      const eyeY = rect.top + rect.height / 2;
      const angle = Math.atan2(e.clientY - eyeY, e.clientX - eyeX);
      const moveX = Math.cos(angle) * 3;
      const moveY = Math.sin(angle) * 3;
      pupil.style.transform = `translate(${moveX}px, ${moveY}px)`;
    });
  });

  // 2. Smart Back Button
  if (backBtn) {
    backBtn.addEventListener("click", (e) => {
      if (document.referrer && document.referrer.includes(window.location.host)) {
        e.preventDefault();
        window.history.back();
      }
    });
  }
});