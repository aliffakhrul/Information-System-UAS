"use strict";
const toggle = document.getElementById("nav-toggle");
const mobile = window.matchMedia("(max-width: 800px)");
function resetNavigation() {
  document.body.classList.remove("nav-open", "nav-hidden");
  toggle?.setAttribute("aria-expanded", String(!mobile.matches));
}
toggle?.addEventListener("click", () => {
  const open = mobile.matches
    ? document.body.classList.toggle("nav-open")
    : !document.body.classList.toggle("nav-hidden");
  toggle.setAttribute("aria-expanded", String(open));
});
mobile.addEventListener("change", resetNavigation);
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && mobile.matches) resetNavigation();
});
resetNavigation();
