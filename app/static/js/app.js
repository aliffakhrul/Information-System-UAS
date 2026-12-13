"use strict";
document.querySelectorAll('main table').forEach(table=>{if(!table.closest('.table-wrap')){const wrap=document.createElement('div');wrap.className='table-wrap';table.before(wrap);wrap.append(table);}});
let confirmedForm=null;
const confirmDialog=document.getElementById('confirm-dialog');
document.addEventListener('submit', event => {
  const form=event.target;
  if(form.closest('#confirm-dialog')) return;
  const action=form.getAttribute('action')||'';
  if(/\/(delete|hapus|approve)$/.test(action) && confirmedForm!==form){
    event.preventDefault();
    if(confirmDialog){
      confirmDialog.dataset.formAction=action;
      confirmDialog._pendingForm=form;
      confirmDialog.showModal();
    }else if(window.confirm('Lanjutkan tindakan ini?')){confirmedForm=form;form.requestSubmit(event.submitter);}
    return;
  }
  if(form.method.toLowerCase()==='post'){
    form.setAttribute('aria-busy','true');
    const submit=event.submitter||form.querySelector('button[type=submit],input[type=submit]');
    if(submit){submit.dataset.originalText=submit.textContent||submit.value;setTimeout(()=>{submit.disabled=true;if(submit.tagName==='INPUT')submit.value='Memproses…';else submit.textContent='Memproses…';},0);}
  }
});
confirmDialog?.addEventListener('close',()=>{
  if(confirmDialog.returnValue==='confirm' && confirmDialog._pendingForm){confirmedForm=confirmDialog._pendingForm;confirmedForm.requestSubmit();}
  confirmDialog._pendingForm=null;
});
document.querySelectorAll('.toast-dismiss').forEach(button=>button.addEventListener('click',()=>button.closest('.toast').remove()));
window.addEventListener('pageshow',()=>{document.querySelectorAll('[aria-busy=true]').forEach(form=>{form.removeAttribute('aria-busy');form.querySelectorAll('[data-original-text]').forEach(button=>{button.disabled=false;if(button.tagName==='INPUT')button.value=button.dataset.originalText;else button.textContent=button.dataset.originalText;});});});
const toggle = document.getElementById("nav-toggle");
const mobile = window.matchMedia("(max-width: 800px)");
function resetNavigation() {
  document.body.classList.remove("nav-open", "nav-hidden", "nav-collapsed");
  toggle?.setAttribute("aria-expanded", String(!mobile.matches));
}
toggle?.addEventListener("click", () => {
  const open = mobile.matches
    ? document.body.classList.toggle("nav-open")
    : !document.body.classList.toggle("nav-collapsed");
  toggle.setAttribute("aria-expanded", String(open));
});
mobile.addEventListener("change", resetNavigation);
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && mobile.matches) resetNavigation();
});
resetNavigation();
document.getElementById('nav-backdrop')?.addEventListener('click', resetNavigation);
document.querySelectorAll('.sidebar nav a').forEach(link => link.addEventListener('click', () => { if (mobile.matches) resetNavigation(); }));
document.querySelectorAll('[data-password]').forEach(button => {
  button.addEventListener('click', () => {
    const input = document.getElementById(button.dataset.password);
    const visible = input.type === 'password';
    input.type = visible ? 'text' : 'password';
    button.setAttribute('aria-pressed', String(visible));
    button.textContent = visible ? 'Sembunyikan kata sandi' : 'Tampilkan kata sandi';
  });
});
