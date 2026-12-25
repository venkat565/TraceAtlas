const $ = s => document.querySelector(s);
let historyRows = JSON.parse(localStorage.getItem("atlas-v2") || "[]");
function remember(rows) {
  historyRows=rows.slice(0,15);
  localStorage.setItem("atlas-v2", JSON.stringify(historyRows));
  $("#past").replaceChildren();
  $("select").selectedIndex=0;
  $("select").options[1].disabled=!historyRows.length;
  for(const row of historyRows){
    const item=add($("#past"),"details","");
    add(item,"summary",row.q);
    add(item,"p",row.answer);
    add(item,"small",row.sources);
    add(item,"button","Ask again").onclick=()=>{$("textarea").value=row.q;$("textarea").focus()};
  }
}
$("#clear").onclick=()=>remember([]);
remember(historyRows);
function add(parent, tag, text) {
  const node = document.createElement(tag);
  node.textContent = text;
  parent.append(node);
  return node;
}
async function run(url, method='GET', body) {
  $('article').hidden = true;
  $('[role=status]').textContent = 'Working…';
  const controls = document.querySelectorAll('button,input,textarea');
  controls.forEach(c => c.disabled=true);
  try {
    const headers = {'X-Atlas':'1'};
    if(typeof body==='string') headers['Content-Type']='application/json';
    const r = await fetch('/api/'+url,{headers,method,body});
    const d = await r.json();
    if(!r.ok) throw Error(d.error);
    $('[role=status]').textContent = d.warning || '';
    if(d.files) {
      $('#models').textContent = d.vector+' / '+d.chat;
      $('#count').textContent = d.files.length+' documents · '+d.chunks+' passages';
      $('#files').replaceChildren();
      for(const f of d.files){
        const btn = add(add($('#files'),'li',f),'button','×');
        btn.ariaLabel='Remove '+f;
        btn.onclick=()=>{if(confirm('Remove '+f+'?')) run('files/'+encodeURIComponent(f),'DELETE')};
      }
      examples(d.files);
      $('#online').textContent='System online';
      $('#online').classList.add('ready');
    } else {
      const q=JSON.parse(body).question;
      remember([{q,answer:d.answer,sources:d.hits.map((h,i)=>'['+(i+1)+'] '+h.source+' '+h.section).join(' · ')},...historyRows]);
      tab(true);
      $('article').hidden=false;
      document.body.classList.remove('toggle');
      requestAnimationFrame(()=>$('article').scrollIntoView({block:'nearest'}));
      $('#mode').textContent=d.mode.toUpperCase()+' · '+d.ms+' ms';
      $('#answer').textContent=d.answer;
      $('#hits').replaceChildren();
      d.hits.forEach((h,i)=>{
        const el=add($('#hits'),'details','');
        el.open=i===0;
        add(el,'summary','['+(i+1)+'] '+h.source+' · '+(h.section || 'Passage '+h.chunk));
        add(el,'p',h.text);
        if(h.bm25 !== undefined) add(el,'small','BM25 '+h.bm25+' / cosine '+h.cosine+' / chunk '+h.chunk);
      });
    }
  } catch(e){
    if(e instanceof TypeError){
      $('#online').textContent='Offline';
      $('#online').classList.remove('ready');
    }
    $('[role=status]').textContent=e.message}
  finally {controls.forEach(c=>c.disabled=false)}
}
$('#sample').onclick=()=>run('sample','POST');
$('#file').onchange=e=>{
  if(!e.target.files.length)return;
  const data=new FormData();
  data.append('file',e.target.files[0]);
  e.target.value='';
  run('files','POST',data);
};
$('form').onsubmit=e=>{e.preventDefault();run('ask','POST',JSON.stringify({question:$('textarea').value,previous:$('select').selectedIndex===1 ? historyRows[0]?.q : ''}))};

function examples(files){
  const rows=[
    ['recovery.md','How long are database backups retained?','M2 5a10 3 0 1 0 20 0a10 3 0 1 0-20 0v14a10 3 0 0 0 20 0V5M2 12a10 3 0 0 0 20 0'],
    ['incidents.md','Who coordinates incident mitigation?','M12 1L2 5v6q0 7 10 12 10-5 10-12V5zM12 8v5m0 3v1'],
    ['access.md','Who approves emergency access?','M10 11a7 7 0 1 1 4 4l-2 2H9v3H6v2H2v-4zM16 7a1 1 0 1 0 2 0a1 1 0 1 0-2 0']
  ];
  if(files.some(f=>/resume/i.test(f))) rows[0]=['','Summarize my resume in 100 words.','M5 2h10l5 5v15H5zM14 2v6h6M9 12h7m-7 5h7'];
  $('#examples').replaceChildren();
  for(const [file,q,path] of rows){
    const btn=add($('#examples'),'button',q);
    const icon=document.createElementNS('http://www.w3.org/2000/svg','svg');
    icon.setAttribute('viewBox','0 0 24 24');
    const line=document.createElementNS(icon.namespaceURI,'path');
    line.setAttribute('d',path);
    icon.append(line);
    btn.prepend(icon);
    btn.onclick=()=>{
      $('textarea').value=q;
      $('select').selectedIndex=0;
      if(file && !files.includes(file)){
        $('[role=status]').textContent='Load sample runbooks in the Library to try this question, then press Search.';
        if(innerWidth<=960) document.body.classList.add('toggle');
        $('#sample').focus();
        return;
      }
      $('form').requestSubmit();
    };
  }
}
const menu=$('#menu');
menu.onclick=()=>document.body.classList.toggle('toggle');
$('main').addEventListener('click',e=>{
  if(innerWidth<=960 && e.target!==menu) document.body.classList.remove('toggle');
},true);
document.addEventListener('keydown',e=>{
  if(e.key==='Escape' && innerWidth<=960) document.body.classList.remove('toggle');
});
$('#help').onclick=()=>$('dialog').showModal();
$('#close').onclick=()=>$('dialog').close();
function tab(search){
  $('#workspace').classList.toggle('active',!search);
  $('#searchTab').classList.toggle('active',search);
  if(search) $('textarea').focus();
  else { $('article').hidden=true; $('[role=status]').textContent=''; window.scrollTo(0,0); }
}
$('#workspace').onclick=()=>tab(false);
$('#searchTab').onclick=()=>tab(true);
$('textarea').onkeydown=e=>{
  if(e.key==='Enter' && !e.shiftKey){e.preventDefault();$('form').requestSubmit()}
};
run('library');
