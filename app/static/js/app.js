"use strict";
document.addEventListener('submit', event => {
  const action = event.target.getAttribute('action') || '';
  if (/\/(delete|hapus|approve)$/.test(action) && !window.confirm('Lanjutkan tindakan ini? Data historis yang terkunci tidak dapat diubah.')) event.preventDefault();
});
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
document.querySelectorAll('[data-password]').forEach(button => {
  button.addEventListener('click', () => {
    const input = document.getElementById(button.dataset.password);
    const visible = input.type === 'password';
    input.type = visible ? 'text' : 'password';
    button.setAttribute('aria-pressed', String(visible));
    button.textContent = visible ? 'Sembunyikan kata sandi' : 'Tampilkan kata sandi';
  });
});
