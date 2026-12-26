// 세무법인 선율 — 공통 JS (모바일 메뉴 토글 + FAQ 아코디언)
(function(){
  var menuBtn=document.getElementById('menuBtn');
  var navLinks=document.getElementById('navLinks');
  if(menuBtn&&navLinks){
    menuBtn.addEventListener('click',function(){
      var open=navLinks.classList.toggle('open');
      menuBtn.setAttribute('aria-expanded',open);
      menuBtn.textContent=open?'✕':'≡';
    });
    document.addEventListener('keydown',function(e){
      if(e.key==='Escape' && navLinks.classList.contains('open')){
        navLinks.classList.remove('open');menuBtn.setAttribute('aria-expanded','false');menuBtn.textContent='≡';menuBtn.focus();
      }
    });
    navLinks.querySelectorAll('a').forEach(function(a){
      a.addEventListener('click',function(){
        navLinks.classList.remove('open');
        menuBtn.setAttribute('aria-expanded','false');
        menuBtn.textContent='≡';
      });
    });
  }
  // Native details/summary provides accessible FAQ behavior.
})();
