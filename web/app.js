{
const B=JSON.parse(document.getElementById('data').textContent);
const S={}; const order=[]; const blockOf={};
const secOf={};{let cs='';B.forEach(b=>{if(b.type==='h2')cs=(b.num?b.num+'. ':'')+b.html;else if(b.type==='h3')cs=b.num+' '+b.html;(b.sents||[]).forEach(s=>{S[s.id]=s;order.push(s.id);blockOf[s.id]=b.id;secOf[s.id]=b.type==='float'?b.kind+' '+b.num+' caption':cs})})}
const notes={}; let db=null, meta={bookmark:null,progress:null};
const $=id=>document.getElementById(id);
const esc=t=>String(t).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const plain=h=>{const d=document.createElement('div');d.innerHTML=h;return d.textContent};
const docId=sid=>sid.replace(/[^A-Za-z0-9_\-.~:@+]/g,'_');
const has=n=>!!(n&&(n.text||n.edit));
$('tot').textContent=order.length;
const typeset=els=>{try{if(window.MathJax&&MathJax.typesetPromise)MathJax.typesetPromise(els).catch(()=>{})}catch(e){}};

/* word-level diff between the original sentence and the edited one; $...$ stays one token */
const tok=s=>s.match(/\$[^$]*\$|\s+|[^\s$]+/g)||[];
function diffHTML(a,b){
  const A=tok(a),Bt=tok(b),n=A.length,m=Bt.length;
  const L=Array.from({length:n+1},()=>new Int16Array(m+1));
  for(let i=n-1;i>=0;i--)for(let j=m-1;j>=0;j--)L[i][j]=A[i]===Bt[j]?L[i+1][j+1]+1:Math.max(L[i+1][j],L[i][j+1]);
  const out=[];let i=0,j=0;const push=(k,x)=>{const l=out[out.length-1];if(l&&l[0]===k)l[1]+=x;else out.push([k,x])};
  while(i<n&&j<m){if(A[i]===Bt[j]){push('=',A[i]);i++;j++}else if(L[i+1][j]>=L[i][j+1]){push('-',A[i]);i++}else{push('+',Bt[j]);j++}}
  while(i<n)push('-',A[i++]);while(j<m)push('+',Bt[j++]);
  return out.map(([k,x])=>k==='='?esc(x):k==='-'?(x.trim()?`<del>${esc(x)}</del>`:''):(x.trim()?`<ins>${esc(x)}</ins>`:esc(x))).join('');
}
const orig=sid=>plain(S[sid].html);

function sentHTML(s){return `<span class="s" data-sid="${s.id}"><span class="tx">${s.html}</span><span class="sid">${s.id}</span></span> `}
function render(){
  const out=[];
  for(const b of B){
    if(b.type==='title') out.push(`<h1 class="title">${b.html}</h1>`);
    else if(b.type==='h2') out.push(`<h2>${b.num?b.num+'. ':''}${b.html}</h2>`);
    else if(b.type==='h3') out.push(`<h3>${b.num} ${b.html}</h3>`);
    else if(b.type==='eq') out.push(`<div class="eq">$$${esc(b.tex)}\\tag{${b.num}}$$</div>`);
    else if(b.type==='p') out.push(`<div class="blk" data-b="${b.id}"><p>${b.sents.map(sentHTML).join('')}</p><div class="slot"></div></div>`);
    else if(b.type==='li') out.push(`<div class="blk" data-b="${b.id}"><ul style="margin:0;padding:0"><li class="pitem">${b.sents.map(sentHTML).join('')}</li></ul><div class="slot"></div></div>`);
    else if(b.type==='float'){
      const inner=b.img?`<img src="${b.img}" alt="${b.kind} ${b.num}" loading="lazy">`:'';
      const cap=`<figcaption><span class="lab">${b.kind} ${b.num}.</span>${b.sents.map(sentHTML).join('')}</figcaption>`;
      const tbl=b.table?`<div class="tbl"><table>${b.table.map(r=>`<tr>${r.map(c=>`<td colspan="${c.span}">${c.t}</td>`).join('')}</tr>`).join('')}</table></div>`:'';
      out.push(`<div class="blk" data-b="${b.id}"><figure>${b.table?cap+tbl:inner+cap}</figure><div class="slot"></div></div>`);
    }
  }
  $('paper').innerHTML=out.join('');
  const segs=[];let cur=null;
  for(const b of B){ if(b.type==='h2'){cur={name:b.num||b.html,ids:[]};segs.push(cur)} else if(b.sents&&cur) cur.ids.push(...b.sents.map(s=>s.id)); }
  $('strip').innerHTML=segs.filter(g=>g.ids.length).map(g=>`<div class="seg"><div class="ticks">${g.ids.map(i=>`<i data-go="${i}" title="${i}"></i>`).join('')}</div><span>${esc(g.name.length>14?g.name.slice(0,12)+'…':g.name)}</span></div>`).join('');
  if(window.MathJax&&MathJax.typesetPromise) typeset([$('paper')]);
  else window.addEventListener('load',()=>typeset([$('paper')]));
}

/* show an edited sentence as a diff; restore the original otherwise */
function paintSentence(el){
  const sid=el.dataset.sid,n=notes[sid],tx=el.querySelector('.tx');
  const want=n&&n.edit?'ed:'+n.edit:'orig';
  if(tx.dataset.state===want) return;
  tx.dataset.state=want;
  tx.innerHTML=n&&n.edit?diffHTML(orig(sid),n.edit):S[sid].html;
  typeset([tx]);
}
function paint(){
  const ids=order.filter(i=>has(notes[i]));
  document.querySelectorAll('.s').forEach(e=>{const n=notes[e.dataset.sid];e.classList.toggle('has',!!(n&&n.text)&&!(n&&n.edit));e.classList.toggle('ed',!!(n&&n.edit));e.classList.toggle('bm',meta.bookmark&&meta.bookmark.sid===e.dataset.sid);paintSentence(e)});
  document.querySelectorAll('.strip i').forEach(e=>{const g=e.dataset.go;e.classList.toggle('has',has(notes[g]));e.classList.toggle('bmk',!!(meta.bookmark&&meta.bookmark.sid===g));e.classList.toggle('prog',!!(meta.progress&&meta.progress.sid===g))});
  $('n').textContent=ids.length; $('n2').textContent=ids.length?`(${ids.length})`:'';
  const bm=meta.bookmark&&S[meta.bookmark.sid]?meta.bookmark.sid:null, pr=meta.progress&&S[meta.progress.sid]?meta.progress.sid:null;
  $('gobm').hidden=!bm; if(bm) $('gobm').textContent='Back to bookmark · '+bm;
  $('goprog').hidden=!pr||pr===bm; if(pr) $('goprog').textContent='Last read · '+pr;
  const byBlock={};ids.forEach(i=>(byBlock[blockOf[i]]=byBlock[blockOf[i]]||[]).push(i));
  const card=i=>{const n=notes[i];return (n.edit?`<div class="ed"><b>Edited to:</b> ${esc(n.edit)}</div>`:'')+(n.text?`<div class="t">${esc(n.text)}</div>`:'')};
  document.querySelectorAll('.blk').forEach(el=>{
    const list=byBlock[el.dataset.b]||[];
    el.classList.toggle('hasnote',list.length>0);
    const slot=el.querySelector('.slot');
    if(slot.querySelector('.editor')) return;
    slot.innerHTML=list.map(i=>`<div class="inote" data-go="${i}"><span class="k">${i}</span>${card(i)}</div>`).join('');
  });
  $('list').innerHTML=ids.length?ids.map(i=>`<div class="note" data-go="${i}"><div class="k">${i}${notes[i].edit?' · edited':''}</div>${notes[i].edit?'':`<div class="q">${esc(orig(i))}</div>`}${card(i)}</div>`).join(''):'<p class="empty">Click any sentence in the text to comment on it or edit it.</p>';
  if(notes._general&&document.activeElement!==$('gen')) $('gen').value=notes._general.text||'';
  typeset([$('list'),...document.querySelectorAll('.inote')]);
}

function openEditor(sid){
  closeEditor();
  const el=document.querySelector(`.s[data-sid="${CSS.escape(sid)}"]`); el.classList.add('sel');
  const slot=el.closest('.blk').querySelector('.slot');
  const n=notes[sid]||{};
  const isBm=meta.bookmark&&meta.bookmark.sid===sid;
  slot.innerHTML=`<div class="editor"><div class="meta">Sentence ${esc(sid)}</div>
  <label for="ed">Edit this sentence <span class="hint">(change it in place; keep $…$ maths as it is)</span></label>
  <textarea id="ed" class="edit">${esc(n.edit||orig(sid))}</textarea>
  <label for="ta">Comment <span class="hint">(optional: say why, or just comment without editing)</span></label>
  <div class="chips">${['Unclear','Delete this','Simplify','Does not follow on','Check numbers/facts','Wrong word'].map(c=>`<button type="button" data-chip="${c}">${c}</button>`).join('')}</div>
  <textarea id="ta" class="cmt" placeholder="Your comment">${esc(n.text||'')}</textarea>
  <div class="row"><button class="primary" id="sv">Save</button><button id="cx">Cancel</button>${n.edit?'<button id="rv">Restore original</button>':''}${has(n)?'<button id="dl">Delete all</button>':''}<button id="bmk" class="bmb" style="border-color:var(--orange);color:var(--orange)">${isBm?'Remove bookmark':'Bookmark here'}</button><span class="msg" id="msg">⌘/Ctrl + Enter to save</span></div></div>`;
  slot.querySelectorAll('[data-chip]').forEach(b=>b.onclick=()=>{const t=$('ta');t.value=(t.value?t.value.trim()+'; ':'')+b.dataset.chip;t.focus()});
  const doSave=()=>{let e=$('ed').value.replace(/\s+/g,' ').trim();if(e===orig(sid).replace(/\s+/g,' ').trim())e='';save(sid,$('ta').value.trim(),e)};
  $('sv').onclick=doSave;
  $('cx').onclick=()=>{closeEditor();paint()};
  if($('rv')) $('rv').onclick=()=>save(sid,$('ta').value.trim(),'');
  if($('dl')) $('dl').onclick=()=>save(sid,'','');
  $('bmk').onclick=()=>setMeta('bookmark',isBm?null:{sid,at:new Date().toISOString()}).then(()=>{closeEditor();paint()});
  slot.querySelectorAll('textarea').forEach(x=>x.addEventListener('keydown',e=>{if(e.key==='Enter'&&(e.metaKey||e.ctrlKey))doSave()}));
  setTimeout(()=>$('ed').focus({preventScroll:true}),0);
}
function closeEditor(){document.querySelectorAll('.s.sel').forEach(e=>e.classList.remove('sel'));document.querySelectorAll('.editor').forEach(e=>e.parentNode.innerHTML='')}

function localGet(){try{return JSON.parse(localStorage.getItem('paperproof:'+document.title)||'{"notes":{},"meta":{}}')}catch(e){return{notes:{},meta:{}}}}
function localPut(L){try{localStorage.setItem('paperproof:'+document.title,JSON.stringify(L))}catch(e){}}
async function save(sid,text,edit){
  const body={sid,text,edit:edit||'',sentence:S[sid]?orig(sid).slice(0,800):'',tex:S[sid]?S[sid].tex:'',updatedAt:new Date().toISOString()};
  const keep=text||edit;
  try{
    if(db){ if(keep) await db.doc('notes/'+docId(sid)).set(body); else await db.doc('notes/'+docId(sid)).delete(); }
    else { const L=localGet(); if(keep)L.notes[sid]=body; else delete L.notes[sid]; localPut(L); }
    if(keep) notes[sid]=body; else delete notes[sid];
    if(sid!=='_general') closeEditor(); paint(); return true;
  }catch(e){ const m=$('msg')||$('genmsg'); if(m) m.textContent='Not saved ('+(e&&e.code||'error')+'); please try again'; return false }
}
async function setMeta(k,v){
  meta[k]=v;
  try{ if(db){ if(v) await db.doc('meta/'+k).set(v); else await db.doc('meta/'+k).delete(); } else { const L=localGet(); L.meta[k]=v; localPut(L); } }catch(e){}
  paint();
}

function go(sid){
  const el=document.querySelector(`.s[data-sid="${CSS.escape(sid)}"]`); if(!el) return;
  if(document.body.classList.contains('only')&&!el.closest('.blk').classList.contains('hasnote')) $('only').click();
  el.scrollIntoView({behavior:'smooth',block:'center'});
  el.classList.add('sel'); setTimeout(()=>{if(!el.closest('.blk').querySelector('.editor'))el.classList.remove('sel')},1600);
}

document.addEventListener('click',e=>{
  if(e.target.closest('.editor')) return;
  const s=e.target.closest('.s'); if(s){openEditor(s.dataset.sid);return}
  const g=e.target.closest('[data-go]'); if(g){go(g.dataset.go);if(!e.target.closest('.strip'))openEditor(g.dataset.go)}
});
$('gobm').onclick=()=>meta.bookmark&&go(meta.bookmark.sid);
$('goprog').onclick=()=>meta.progress&&go(meta.progress.sid);
$('only').onclick=()=>{document.body.classList.toggle('only');$('only').classList.toggle('on')};
$('gensave').onclick=async()=>{if(await save('_general',$('gen').value.trim(),''))$('genmsg').textContent='Saved'};
$('done').onclick=async()=>{
  const n=order.filter(i=>has(notes[i])).length;
  try{ if(db) await db.doc('meta/status').set({done:true,count:n,at:new Date().toISOString()}); }catch(e){}
  $('status').innerHTML=`<div class="warn">Recorded: ${n} comments or edits. Go back to your conversation with Claude and say the comments are ready; Claude will read them all and revise the paper.</div>`;
};

/* reading position: the first sentence below the sticky header, saved a moment after scrolling stops */
let progTimer=null;
window.addEventListener('scroll',()=>{
  clearTimeout(progTimer);
  progTimer=setTimeout(()=>{
    const top=document.querySelector('header.top').getBoundingClientRect().bottom+8;
    const el=[...document.querySelectorAll('.s')].find(e=>e.getBoundingClientRect().bottom>top);
    if(el&&(!meta.progress||meta.progress.sid!==el.dataset.sid)) setMeta('progress',{sid:el.dataset.sid,at:new Date().toISOString()});
  },2000);
},{passive:true});

function renderResolved(R){
  R=R.filter(v=>v&&v.sid);
    const rank=v=>{const k=order.indexOf(v.sid);return k<0?1e6:k};
    R.sort((a,b)=>rank(a)-rank(b));
    document.querySelectorAll('.nres').forEach(e=>e.textContent='('+R.length+')');
    if(!R.length){$('reslist').innerHTML='<p class="empty">Nothing resolved yet.</p>';return}
    let html='',last=null;
    for(const v of R){
      const sec=v.section||secOf[v.sid]||'Other';
      if(sec!==last){html+=`<div class="rsec">${esc(sec)}</div>`;last=sec}
      html+=`<div class="ritem"><div class="k" data-go="${esc(v.sid)}">${esc(v.sid)} ↗</div><div class="row2">
        <span class="lab">Before</span><span class="was">${esc(v.sentence||'')}</span>
        ${v.edit?`<span class="lab">Your edit</span><span class="you">${esc(v.edit)}</span>`:''}
        ${v.text?`<span class="lab">Comment</span><span class="you">${esc(v.text)}</span>`:''}
        <span class="lab">Action</span><span class="rp">${esc(v.reply||'Resolved')}</span>
        <span class="lab">Now</span><span class="now">${esc(v.after||'')}</span></div></div>`;
    }
    $('reslist').innerHTML=html; typeset([$('reslist')]);
}
/* a sample state embedded in the page (examples and screenshots): shown when there is no shared store */
const SAMPLE=(()=>{try{return JSON.parse(document.getElementById('sample').textContent)}catch(e){return null}})();
render();
{const L=localGet();Object.assign(notes,L.notes||{});Object.assign(meta,L.meta||{});paint()}
(async()=>{
  try{ db=window.claude&&await window.claude.use('db'); }catch(e){ db=null }
  if(!db&&SAMPLE){
    if(!Object.keys(notes).length) Object.assign(notes,SAMPLE.notes||{});
    if(SAMPLE.meta) Object.assign(meta,SAMPLE.meta);
    renderResolved(SAMPLE.resolved||[]); paint();
    $('status').innerHTML='<div class="warn">Example page: the comments and resolved items are samples. Your own comments are kept in this browser.</div>'; return }
  if(!db){ $('status').innerHTML='<div class="warn">Cannot reach the shared comment store, so comments are kept only in this browser. Open this page on claude.ai to share them with Claude.</div>'; return }
  for(const k of Object.keys(notes)) delete notes[k];
  db.collection('notes').onSnapshot(snap=>{
    for(const k of Object.keys(notes)) delete notes[k];
    snap.docs.forEach(d=>{const v=d.data(); if(v&&v.sid) notes[v.sid]=v});
    paint();
  },err=>{$('status').innerHTML='<div class="warn">Sync interrupted ('+esc(err.code)+'); reload the page to resume.</div>'});
  db.collection('resolved').onSnapshot(snap=>renderResolved(snap.docs.map(d=>d.data())),()=>{});
  db.collection('meta').onSnapshot(snap=>{
    const got={};snap.docs.forEach(d=>got[d.id]=d.data());
    meta.bookmark=got.bookmark||null; if(got.progress) meta.progress=got.progress; paint();
  },()=>{});
})();
}
