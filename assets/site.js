// 세무법인 선율 — 공통 JS (모바일 메뉴 및 접근성)
(function(){
  const menuBtn=document.getElementById('menuBtn');
  const navLinks=document.getElementById('navLinks');
  if(!menuBtn||!navLinks)return;
  function setOpen(open,restoreFocus){
    navLinks.classList.toggle('open',open);
    menuBtn.setAttribute('aria-expanded',String(open));
    menuBtn.setAttribute('aria-label',open?'메뉴 닫기':'메뉴 열기');
    menuBtn.textContent=open?'✕':'≡';
    if(restoreFocus)menuBtn.focus();
  }
  menuBtn.addEventListener('click',()=>setOpen(!navLinks.classList.contains('open'),false));
  document.addEventListener('keydown',e=>{
    if(e.key==='Escape'&&navLinks.classList.contains('open'))setOpen(false,true);
  });
  navLinks.querySelectorAll('a').forEach(a=>a.addEventListener('click',()=>setOpen(false,false)));
  document.documentElement.classList.add('menu-ready');
})();
