/* This prospective extension preserves the frozen prototype's route model and
 * uses the actual independent content scrollport, not the window's scroll. */
const f07Scroll = () => document.querySelector('.main');
navigate = function(r, returning=false) {
  if (!returning) history.push({...route,query,filter,scroll:f07Scroll().scrollTop});
  route=r;query=r.query||'';filter=r.filter||'Installed';render();
  f07Scroll().scrollTop=returning?(r.scroll||0):0;
};
document.addEventListener('click',e=>{
  const el=e.target.closest('[data-action]');
  if(el && el.dataset.action.startsWith('tab:'))f07Scroll().scrollTop=0;
});
