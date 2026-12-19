(() => {
 const search=document.querySelector('#paper-query'), bar=document.querySelector('#filters'), count=document.querySelector('#paper-count'), empty=document.querySelector('#no-results');
 if(!search || !bar || !count || !empty) return;
 const entries=[...document.querySelectorAll('.paper')].map(el=>({el, text:(el.textContent+' '+el.dataset.doi).normalize('NFKC').toLowerCase(),cat:el.dataset.topic}));
 let active='all'; const clean=x=>x.normalize('NFKC').toLowerCase().trim();
 const apply=()=>{let n=0;const terms=clean(search.value).split(/\s+/).filter(Boolean);
  for(const {el,text,cat} of entries){const show=(active==='all'||cat===active)&&terms.every(t=>text.includes(t));el.hidden=!show;if(show)n++;}
  count.textContent=n===entries.length?n+' works':n+' of '+entries.length+' works';empty.hidden=n>0;
 };
 bar.addEventListener('click',e=>{const b=e.target.closest('button[data-topic]');if(!b)return;active=b.dataset.topic;for(const btn of bar.querySelectorAll('button'))btn.setAttribute('aria-pressed',String(btn===b));apply();});
 search.addEventListener('input',apply);document.querySelector('#search-panel').hidden=false;apply();
})();
