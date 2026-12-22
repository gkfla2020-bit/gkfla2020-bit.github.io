(() => {
  const tabs = [...document.querySelectorAll('.sheet-tabs button')];
  const panels = tabs.map(tab => document.getElementById(tab.getAttribute('aria-controls')));
  function select(i, focus) {
    tabs.forEach((t,j) => { t.setAttribute('aria-selected',j===i?'true':'false'); t.tabIndex = i===j ? 0 : -1; panels[j].hidden = j!==i; });
    document.getElementById('range-note').textContent=panels[i].dataset.range;
    if(focus) tabs[i].focus();
  }
  tabs.forEach((t,i) => {
    panels[i].setAttribute('role','tabpanel'); panels[i].setAttribute('aria-labelledby',t.id);
    t.addEventListener('click', () => select(i,false));
    t.addEventListener('keydown', e => {
      const n = tabs.length;
      const next = {ArrowLeft:(i+n-1)%n,ArrowRight:(i+1)%n,Home:0,End:n-1}[e.key];
      if(next!==undefined){e.preventDefault();select(next,true);}
    });
  });
  select(0,false);document.querySelector('.sheet-bar').hidden=false;
  document.querySelectorAll('.plain-label').forEach(e=>{e.hidden=true;});
})();
