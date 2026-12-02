(function(){
var $=function(s,r){return (r||document).querySelector(s)};
var MO=['janvier','février','mars','avril','mai','juin','juillet','août','septembre','octobre','novembre','décembre'];
function dfr(d){var p=d.split('-');return (+p[2])+' '+MO[+p[1]-1]+' '+p[0]}
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
var IG='<svg viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="5" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="12" cy="12" r="4.2" fill="none" stroke="currentColor" stroke-width="2"/></svg>';
var FB='<svg viewBox="0 0 24 24"><path fill="currentColor" d="M13.5 21v-7.5H16l.4-3h-2.9V8.6c0-.9.3-1.5 1.5-1.5h1.5V4.4c-.3 0-1.2-.1-2.2-.1-2.2 0-3.7 1.3-3.7 3.8v2.4H8v3h2.6V21z"/></svg>';
var WEB='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/></svg>';
function socs(p){var h='';if(p.ig)h+='<a href="'+esc(p.ig)+'" target="_blank" rel="noopener" aria-label="Instagram de '+esc(p.nom)+'">'+IG+'</a>';if(p.fb)h+='<a href="'+esc(p.fb)+'" target="_blank" rel="noopener" aria-label="Facebook de '+esc(p.nom)+'">'+FB+'</a>';if(p.site)h+='<a href="'+esc(p.site)+'" target="_blank" rel="noopener" aria-label="Site de '+esc(p.nom)+'">'+WEB+'</a>';return '<span class="socs">'+h+'</span>'}
function ini(n){return n.split(' ').map(function(w){return w[0]}).join('').slice(0,2)}
var page=document.body.dataset.page;

if(page==='hub'){fetch('/photos/index.json').then(function(r){return r.json()}).then(function(d){
  function draw(q){q=(q||'').toLowerCase();$('#clist').innerHTML=d.courses.filter(function(c){return !q||(c.nom+' '+c.commune).toLowerCase().indexOf(q)>=0}).map(function(c){
    return '<a class="pcard" href="/photos/'+c.id+'/"><div class="cov" style="background-image:url(/photos/demo/'+c.cover+'_s.webp)"><span>'+c.n+' photos</span></div><div class="pb"><h3>'+esc(c.nom)+'</h3><p>'+dfr(c.date)+' · '+esc(c.commune)+'</p><p>'+c.np+(c.np>1?' photographes':' photographe')+'</p></div></a>'}).join('')}
  draw();$('#q').addEventListener('input',function(e){draw(e.target.value)});
  $('#phlist').innerHTML=d.photographes.map(function(p){return '<div class="ph"><span class="av">'+ini(p.nom)+'</span><span><b>'+esc(p.nom)+'</b><small>'+p.n+' photos · '+p.courses+' course'+(p.courses>1?'s':'')+'</small></span>'+socs(p)+'</div>'}).join('');
})}

if(page==='course'){var id=location.pathname.split('/')[2];fetch('/photos/'+id+'/photos.json').then(function(r){return r.json()}).then(function(d){
  var PH={};d.photographes.forEach(function(p){PH[p.id]=p});var sel='',bib='',cur=[];
  $('#csub').textContent=dfr(d.date)+' · '+d.commune+' · '+d.photos.length+' photos';
  var chips=$('#phchips');if(d.photographes.length>1){chips.innerHTML='<button type="button" class="on" data-ph="">Tous</button>'+d.photographes.map(function(p){return '<button type="button" data-ph="'+p.id+'">'+esc(p.nom)+' <b>'+d.photos.filter(function(x){return x.ph===p.id}).length+'</b></button>'}).join('');
    chips.onclick=function(e){var b=e.target.closest('button');if(!b)return;sel=b.dataset.ph;chips.querySelectorAll('button').forEach(function(x){x.classList.toggle('on',x===b)});draw()}}else chips.remove();
  function draw(){cur=d.photos.filter(function(p){return (!sel||p.ph===sel)&&(!bib||p.dos.indexOf(+bib)>=0)});
    var info=$('#bibinfo');if(bib){info.innerHTML=cur.length?'<b>'+cur.length+' photo'+(cur.length>1?'s':'')+'</b> avec le dossard <b>'+esc(bib)+'</b>. Les numéros sont lus par ordinateur, il peut en manquer : <button type="button" id="all">voir toutes les photos</button>.':'Aucune photo trouvée pour le dossard <b>'+esc(bib)+'</b> pour l\'instant. Les numéros sont lus par ordinateur, il peut en manquer : <button type="button" id="all">voir toutes les photos</button>.';$('#all').onclick=function(){$('#bib').value='';bib='';draw()}}else info.textContent='';
    var g={};cur.forEach(function(p,i){var h=p.t.slice(0,2);(g[h]=g[h]||[]).push(i)});
    $('#plist').innerHTML=Object.keys(g).sort().map(function(h){return '<section class="hgrp"><h2>'+(+h)+' h<small>'+g[h].length+' photos</small></h2><div class="thumbs">'+g[h].map(function(i){var p=cur[i];return '<button type="button" class="th'+(bib?' hit':'')+'" data-i="'+i+'" style="background-image:url(/photos/demo/'+p.f+'_s.webp)" aria-label="Photo de '+esc(PH[p.ph].nom)+', '+p.t+'"><i>'+p.t.replace(':',' h ')+'</i></button>'}).join('')+'</div></section>'}).join('')}
  draw();$('#bib').addEventListener('input',function(e){bib=e.target.value.replace(/\D/g,'');draw()});
  $('#plist').onclick=function(e){var b=e.target.closest('.th');if(b)open(+b.dataset.i)};
  var lb=$('#dlb'),at=0;
  function open(i){at=(i+cur.length)%cur.length;var p=cur[at],ph=PH[p.ph];
    lb.innerHTML='<div class="lbin"><div class="lbt"><span>'+(at+1)+' / '+cur.length+' · '+p.t.replace(':',' h ')+'</span><button class="ib" data-x aria-label="Fermer">×</button></div><div class="lbimg"><img src="/photos/demo/'+p.f+'.webp" alt="Photo de '+esc(ph.nom)+'"><button class="ib nav prev" data-p aria-label="Précédente">‹</button><button class="ib nav next" data-n aria-label="Suivante">›</button></div><div class="lbb"><div class="cred"><span class="av" style="width:40px;height:40px;border-radius:50%;display:grid;place-items:center;background:#2ccfc6;color:#062624;font-weight:800">'+ini(ph.nom)+'</span><span><b>© '+esc(ph.nom)+'</b><small>'+esc(ph.lieu||'')+'</small></span>'+socs(ph)+'</div><div class="dos">Dossards : '+(p.dos.length?p.dos.map(function(n){return '<span>'+n+'</span>'}).join(''):'aucun lu')+'</div><div class="acts"><button data-me>C\'est moi</button><button data-ph="'+p.ph+'">Ses autres photos</button><button class="rm" data-rm>Retirer cette photo</button></div></div></div>';
    if(!lb.open)lb.showModal()}
  lb.onclick=function(e){var t=e.target.closest('button');if(!t)return;if(t.hasAttribute('data-x'))lb.close();else if(t.hasAttribute('data-p'))open(at-1);else if(t.hasAttribute('data-n'))open(at+1);
    else if(t.hasAttribute('data-me'))form('me');else if(t.hasAttribute('data-rm'))form('rm');else if(t.dataset.ph){lb.close();var c=chips.querySelector('[data-ph="'+t.dataset.ph+'"]');if(c)c.click()}};
  document.addEventListener('keydown',function(e){if(!lb.open)return;if(e.key==='ArrowLeft')open(at-1);if(e.key==='ArrowRight')open(at+1)});
  function form(k){var p=cur[at],box=$('#formbox'),f=$('#dform');
    box.innerHTML=k==='me'?'<h2>C\'est toi sur cette photo ?</h2><p>Donne ton numéro de dossard : la photo sortira quand on le cherche.</p><label>N° de dossard<input inputmode="numeric" style="width:100%;min-height:46px;margin-top:4px"></label><p><button class="btn" data-ok>Envoyer</button> <button class="btn ghost" data-c>Annuler</button></p>'
      :'<h2>Retirer cette photo</h2><p>La photo est masquée dès qu\'on a vérifié la demande. Le photographe est prévenu.</p><label>Pourquoi ? <select style="width:100%;min-height:46px;margin-top:4px"><option>C\'est moi et je ne veux pas qu\'elle soit en ligne</option><option>Mon enfant est sur la photo</option><option>Autre raison</option></select></label><label style="display:block;margin-top:10px">Ton adresse mail <small>(pour te répondre)</small><input type="email" style="width:100%;min-height:46px;margin-top:4px"></label><p><button class="btn" data-ok>Envoyer la demande</button> <button class="btn ghost" data-c>Annuler</button></p>';
    box.onclick=function(e){if(e.target.closest('[data-c],[data-ok]')){e.preventDefault();f.close()}};f.showModal()}
  if(location.hash.indexOf('#lb')===0)open(+location.hash.slice(3)||0);
})}

if(page==='depot'){var q=new URLSearchParams(location.search);
  if(q.get('i')){var iv=$('#invite');iv.hidden=false;iv.innerHTML='<b>Bonjour '+esc(q.get('p')||'')+' !</b> Ce lien t\'a été envoyé par Dossard Péi : tes photos seront publiées directement, sans attente.';var f=$('#depot');f.prenom.value=q.get('p')||'';f.nom.value=q.get('n')||'';}
  function add(list){$('#flist').innerHTML+=list.map(function(o){return '<li><img src="'+o.src+'" alt=""><div class="fm"><div class="fn"><b>'+esc(o.name)+'</b><span>'+o.st+'</span></div><progress max="100" value="'+o.v+'"></progress><input placeholder="N° de dossard (facultatif), ex. 154, 87" aria-label="Numéros de dossard sur '+esc(o.name)+'"></div></li>'}).join('')}
  $('#files').addEventListener('change',function(e){add([].map.call(e.target.files,function(f){return {src:URL.createObjectURL(f),name:f.name,st:'prête',v:0}}))});
  if(q.has('demo'))add([['demo-03','IMG_4812.JPG','envoyée',100],['demo-07','IMG_4815.JPG','envoyée',100],['demo-11','IMG_4821.JPG','62 %',62],['demo-15','IMG_4830.JPG','en attente',0]].map(function(a){return {src:'/photos/demo/'+a[0]+'_s.webp',name:a[1],st:a[2],v:a[3]}}));
  $('#depot').addEventListener('submit',function(e){e.preventDefault()});
}
})();
