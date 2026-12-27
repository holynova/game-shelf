const nativeMode=window.GAMEFOLIO_DESKTOP===true;
function viewTab(value,label){return `<button data-switch="${value}" aria-current="${activeView===value?"page":"false"}">${label}</button>`}
'use strict';
const $ = s => document.querySelector(s);
const esc = v => String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const shapes={brand:'<path d="M3 7l7-3v12l-7 3zM14 8l7-3v12l-7 3z"/>',folder:'<path d="M3 7V5h6l2 2h10v12H3z"/>',search:'<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/>',heart:'<path d="M20 5c-3-2-6-1-8 2-2-3-5-4-8-2-4 3-2 7 0 9l8 7 8-7c2-2 4-6 0-9z"/>',next:'<path d="m9 5 7 7-7 7"/>',prev:'<path d="m15 5-7 7 7 7"/>',arrow:'<path d="M4 12h15m-6-6 6 6-6 6"/>',sort:'<path d="M3 6h15M3 12h11M3 18h6m10-9v11m-3-3 3 3 3-3"/>',disk:'<path d="m5 6-3 9v4h20v-4l-3-9zM2 15h20m-6 2h2"/>',close:'<path d="m5 5 14 14M19 5 5 19"/>',star:'<path d="m12 2 3.1 6.3 6.9 1-5 4.9 1.2 6.9-6.2-3.3-6.2 3.3L7 14.2 2 9.3l6.9-1z"/>',list:'<path d="M8 6h13M8 12h13M8 18h13M3 6h.2M3 12h.2M3 18h.2"/>',copy:'<rect x="8" y="8" width="12" height="13" rx="2"/><path d="M15 8V3H3v12h5"/>',plus:'<path d="M12 4v16M4 12h16"/>',refresh:'<path d="M4 10a8 8 0 0 1 14-4l2 3m0-6v6h-6M20 14a8 8 0 0 1-14 4l-2-3m0 6v-6h6"/>'};
const icon=(name,fill=false)=>`<svg aria-hidden="true" viewBox="0 0 24 24"${fill?' style="fill:currentColor"':''}>${shapes[name]}</svg>`;
const fileName=p=>p.split('\\').at(-1);
function stored(key,fallback){try{return JSON.parse(localStorage.getItem('gf-'+key))??fallback}catch{return fallback}}
function save(key,v){try{localStorage.setItem('gf-'+key,JSON.stringify(v))}catch{}}
const extra=nativeMode?[]:stored('extra',[]);
const sourceRoots=[...new Set([...snapshot.roots,...extra.map(x=>x.root)])];
const disabled=new Set(stored('disabled',[]));
const favorites=new Set(stored('favorites',[]));
let games=[],search='',scope='all',order=stored('order','shelf'),detailTitle='',busy=false;
const systemTheme=window.matchMedia('(prefers-color-scheme: dark)');
let chosenTheme=stored('theme',null);
function applyTheme(){
 document.documentElement.dataset.theme=chosenTheme||(systemTheme.matches?'dark':'light');
}
applyTheme();
systemTheme.addEventListener('change',()=>{if(!chosenTheme){applyTheme();render()}});
const norm=s=>String(s||'').normalize('NFKC').toLowerCase().replace(/[^\p{L}\p{N}]/gu,'');
const feedback=m=>{$('#status').textContent=m;clearTimeout(feedback.timer);feedback.timer=setTimeout(()=>$('#status').textContent='',2400)};
function rebuild(){
 const pool=new Map();
 for(const g of [...snapshot.games,...extra.flatMap(e=>e.games)]){
  const paths=g.paths.filter(p=>sourceRoots.some(root=>!disabled.has(root)&&p.startsWith(root+'\\')));
  if(!paths.length)continue;
  const entry=pool.get(g.title);
  if(entry){entry.paths=[...new Set([...entry.paths,...paths])]}else{pool.set(g.title,{...g,paths})}
 }
 games=[...pool.values()];
}
function filtered(){
 let result=games.filter(g=>(scope==='all'||(scope==='fav'?favorites.has(g.title):g.paths.some(p=>p.startsWith(scope+'\\'))))&&[g.title,g.zh,g.genre,...g.paths].join(' ').toLocaleLowerCase().includes(search.trim().toLocaleLowerCase()));
 const name=(a,b)=>a.zh.localeCompare(b.zh,'zh-CN');
 if(order==='recent')result.sort((a,b)=>(b.lastOpened||0)-(a.lastOpened||0));
 if(order==='name')result.sort(name);
 if(order==='rating')result.sort(compareRatings);
 if(order==='path')result.sort((a,b)=>a.paths[0].localeCompare(b.paths[0]));
 return result;
}
const ix=g=>games.indexOf(g);
const artTag=(key,cls='',eager=false)=>key&&art[key]?`<img src="${art[key]}" class="${cls}" alt="" loading="${eager?'eager':'lazy'}">`:'';
const initials=g=>esc(g.title.split(/\s+/).map(s=>s[0]).slice(0,3).join('').toUpperCase());
function coverClass(g) {
  return ['安装包游戏图','任天堂商店'].includes(g.coverSource) ? ' artwork-fit' : '';
}
const thumb=(g,cls='thumb')=>`<span class="${cls}${coverClass(g)}">${artTag(g.cover)||initials(g)}</span>`;
function countScope(s){return games.filter(g=>s==='all'||(s==='fav'?favorites.has(g.title):g.paths.some(p=>p.startsWith(s+'\\')))).length}
function themeButton(){
 const dark=document.documentElement.dataset.theme==='dark';
 const symbol=dark?'<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/>':'<path d="M20 15.2A8.8 8.8 0 0 1 8.8 4 8.8 8.8 0 1 0 20 15.2Z"/>';
 const name=dark?'切换到浅色模式':'切换到深色模式';
 return `<button class="btn theme-toggle" data-act="theme" title="${name}" aria-label="${name}"><svg aria-hidden="true" viewBox="0 0 24 24">${symbol}</svg></button>`;
}
function headerBar(){return `<header class="top"><div class="brand"><span class="logomark">${icon('brand')}</span>游匣 <b>Gamefolio</b></div><nav class="view-nav" aria-label="主视图">${viewTab("gallery","封面收藏馆")}${viewTab("storage","空间分析")}</nav><span class="spacer"></span>${activeView==="gallery"?`<label class="search">${icon('search')}<input id="search" aria-label="搜索游戏" placeholder="搜索游戏…" value="${esc(search)}"><span class="key">/</span></label>`:""}<button class="btn" data-act="roots">${icon('folder')}目录管理</button>${themeButton()}</header>`}
const orders=[['shelf','收藏架顺序'],...(nativeMode?[['recent','最近打开']]:[]),['name','游戏名称'],['rating','评分优先'],['path','安装路径']];
if(!orders.some(([value])=>value===order))order='shelf';
function radioGroup(name,label,options,current){
 return `<div class="radio-group" role="radiogroup" aria-label="${esc(label)}">${options.map(([value,text])=>
  `<label class="radio-option" title="${esc(text)}"><input type="radio" name="${name}" value="${esc(value)}" ${current===value?'checked':''}><span>${esc(text)}</span></label>`).join('')}</div>`;
}
function sortControl(){return radioGroup('order','排序方式',orders,order)}
let preferredColumns=stored('columns',null);
function columnControl(){
 return '<label class="column-control"><span>每行</span><input id="columns" type="range" min="2" max="8" step="1" aria-label="每行游戏数量"><output for="columns"></output></label>';
}
function sizeGallery(){
 const slider=$('#columns'),area=$('.game-scroll');
 if(!slider||!area)return;
 const max=Math.max(2,Math.min(8,Math.floor((area.clientWidth-12+14)/124)));
 const automatic=innerWidth<=520?2:innerWidth<=920?3:innerWidth<=1180?4:5;
 const columns=Math.min(max,Number.isInteger(preferredColumns)?Math.max(2,preferredColumns):automatic);
 slider.max=max;slider.value=columns;
 slider.setAttribute('aria-valuetext',`每行 ${columns} 款游戏`);
 slider.nextElementSibling.value=`${columns} 款`;
 area.style.setProperty('--columns',columns);
}
window.addEventListener('resize',sizeGallery);
document.addEventListener('input',event=>{
 if(event.target.id!=='columns')return;
 preferredColumns=Number(event.target.value);
 sizeGallery();save('columns',preferredColumns);
});
function scopeLabel(){return scope==='all'?'我的游戏库':scope==='fav'?'我的收藏':fileName(scope)}
function empty(){return `<div class="empty">${search?'没有找到匹配的游戏':scope==='fav'?'收藏游戏后，会在这里显示。':'当前目录中没有游戏。'}</div>`}
function favButton(g,full=false){const yes=favorites.has(g.title);return `<button class="${full?'btn':'iconbtn'}" data-fav="${ix(g)}" aria-label="${yes?'取消收藏':'收藏游戏'}" aria-pressed="${yes}" title="${yes?'取消收藏':'收藏游戏'}">${icon('heart',yes)}${full?(yes?'已收藏':'收藏'):''}</button>`}
function validScore(value, max) {
  if (!['number','string'].includes(typeof value) || String(value).trim() === '') return false;
  const number = Number(value);
  return Number.isFinite(number) && number >= 0 && number <= max;
}
function preferredRating(game) {
  if (validScore(game.box, 10)) return {group: 0, label: '小黑盒评分', value: Number(game.box), unit: '/10', source: game.boxSource || 'Game Tier', count: game.boxCount, cls:'heybox'};
  if (validScore(game.steam, 100)) return {group: 1, label: 'Steam 好评率', value: Number(game.steam), unit: '%', source: game.steamSource || 'Game Tier', count: game.count, cls:'steam'};
  return {group:2, value:0};
}
function ratings(game) {
  const rating = preferredRating(game);
  if (!rating.label) return '<div class="ratings missing">暂无评分</div>';
  const displayValue = rating.unit === '/10' ? rating.value.toFixed(1) : Math.round(rating.value);
  if(rating.cls==='heybox'){
    const [tier,label]=heyboxTier(rating.value,rating.count);
    const url=heyboxPage(game);
    const content=`<span class="rating-caption"><span>小黑盒${url?' ↗':''}</span><small>${label}</small></span><strong>${displayValue}<small>/10</small></strong>`;
    const hint=`${game.zh} · 小黑盒评分 ${displayValue} · ${label}`;
    const attrs=`class="ratings heybox" data-tier="${tier}"`;
    return url?`<a ${attrs} href="${url}" target="_blank" rel="noopener noreferrer" aria-label="${esc(hint)}，打开小黑盒游戏页" title="${esc(hint)}，打开小黑盒游戏页">${content}</a>`:
      `<div ${attrs}>${content}</div>`;
  }
  return `<div class="ratings ${rating.cls}"><span>${rating.label}</span><strong>${displayValue}<small>${rating.unit}</small></strong></div>`;
}
function heyboxTier(score,count){
 if(score>=9.5 && count>=500)return ['gold','传奇'];
 if(score>=8.5 && count>=50)return ['purple','史诗'];
 if(score>=7.5)return ['blue','稀有'];
 if(score>=6)return ['green','优秀'];
 return ['neutral','普通'];
}
function heyboxPage(game){
 const prefix='https://api.xiaoheihe.cn/game/get_game_detail_share/?steam_appid=';
 const saved=String(game.boxUrl||'');
 const id=saved.startsWith(prefix)?saved.slice(prefix.length):'';
 const valid=value=>/^[1-9]\d*$/.test(value);
 const match=[game.boxAppid,id,game.appid].find(valid);
 return match?prefix+match:'';
}
function ratingSource(game) {
  const rating = preferredRating(game);
  if (!rating.label) return '';
  const reviews = rating.count ? ` · ${Number(rating.count).toLocaleString()} ${rating.unit === '/10' ? '人评分' : '篇评测'}` : '';
  return `<p class="hint">来源 · ${esc(rating.source)}${reviews}</p>`;
}
function compareRatings(a,b) {
  const left=preferredRating(a), right=preferredRating(b);
  return left.group-right.group || right.value-left.value || a.zh.localeCompare(b.zh,'zh-CN');
}function card(g) {
  const duplicate = g.paths.length > 1 ? `<span class="flag">${g.paths.length} 处安装</span>` : '';
  if(nativeMode)return desktopCard(g,duplicate);
  const artwork = artTag(g.cover) || `<span class="folio">${esc(g.title)}</span>`;
  return `<article class="card native-card"><button class="poster${coverClass(g)}" data-detail="${ix(g)}" aria-label="${esc(g.zh)} · 详情">${artwork}${duplicate}</button><button class="game-details" data-detail="${ix(g)}"><h3>${esc(g.zh)}</h3></button>${ratings(g)}</article>`;
}
function railButton(value, label, glyph) {
  return `<button title="${esc(label)}" data-scope="${esc(value)}" aria-pressed="${value===scope}">${icon(glyph)}<span>${esc(label)}</span><small>${countScope(value)}</small></button>`;
}
function gallery() {
  const list = filtered();
  const dirs = sourceRoots.filter(root => !disabled.has(root));
  return `<div class="shelf-layout"><aside class="shelf-rail" aria-label="游戏库筛选">
    ${railButton('all','全部游戏','list')}${railButton('fav','我的收藏','heart')}
    <div class="rail-roots">${dirs.map(r => railButton(r,r,'folder')).join('')}</div>
    ${nativeMode?'<span class="scan-note" role="status" hidden>正在后台扫描</span>':''}</aside>
    <main class="wrap"><div class="sectionhead"><h1>${esc(scopeLabel())}</h1><span class="counter">${list.length} 款游戏</span>
    ${columnControl()}<span class="spacer"></span>${sortControl()}</div>${nativeMode?desktopGalleryStatus(list):''}
    <div class="game-scroll" tabindex="0" role="region" aria-label="游戏列表">${list.length?`<div class="grid">${list.map(card).join('')}</div>`:nativeMode&&!snapshot.games.length?desktopEmpty():empty()}</div></main></div>`;
}
let previousListKey='',listScroll=0;
function render(){
 const prior=$('.game-scroll');
 if(prior)listScroll=prior.scrollTop;
 const key=JSON.stringify([scope,search,order]);
 if(key!==previousListKey)listScroll=0;
 previousListKey=key;
 const focus=document.activeElement;
 // Keep the live input (including an unfinished IME composition) during a refresh.
 if(activeView==='gallery'&&focus?.id==='search')$('.shelf-layout').outerHTML=gallery();
 else $('#stage').innerHTML=activeView==='storage'?storagePage():headerBar()+gallery();
 if(nativeMode)paintScanProgress();
 sizeGallery();
 const next=$('.game-scroll');
 if(next)next.scrollTop=listScroll;
 if(focus?.matches('input[type=radio]')){
  const selected=[...document.getElementsByName(focus.name)].find(el=>el.checked);
  selected?.focus({preventScroll:true});
 }
}
function show(content){const panel=$('#panel');panel.innerHTML=content;if(!panel.open)panel.showModal()}
const closeBtn=()=>`<button class="iconbtn" data-act="close" aria-label="关闭">${icon('close')}</button>`;
function rootsDialog(){if(nativeMode)return desktopRoots();detailTitle='';show(`<div class="dialoghead"><div><h2>扫描目录</h2><small>勾选要在游戏库中展示的目录</small></div>${closeBtn()}</div>${sourceRoots.map((p,i)=>`<label class="rootline"><input type="checkbox" data-root="${i}" ${disabled.has(p)?'':'checked'}>${icon('disk')}<span><strong class="path">${esc(p)}</strong><small>${snapshot.roots.includes(p)?'本地扫描快照':'浏览器导入'}</small></span></label>`).join('')}<div class="dlgfoot"><button class="btn primary" data-act="add">${icon('plus')}扫描其他目录</button></div><p class="hint" style="margin-top:12px">内置目录使用本次扫描快照。选择其他目录后，浏览器会读取文件名并列出候选启动入口。</p>`)}
function details(g,message=''){detailTitle=g.title;show(`<div class="dialoghead"><span class="kicker">GAME FILE / 游戏档案</span>${closeBtn()}</div><div class="detailhead">${thumb(g,'bookcover')}<div><h2>${esc(g.zh)}</h2><p>${esc(g.title)}</p><p>${esc([g.dev,g.genre].filter(Boolean).join(' · '))}</p>${g.coverSource?`<p>封面来源 · ${esc(g.coverSource)}</p>`:''}</div></div>${ratings(g)}${ratingSource(g)}<h3 class="detailsub">${g.candidate?'候选启动入口':'启动入口'} · ${g.paths.length}</h3>${g.paths.map((p,i)=>`<div class="rootline"><span class="path">${esc(p)}</span><span class="spacer"></span><button class="iconbtn" data-copy="${i}" aria-label="复制路径">${icon('copy')}</button></div>`).join('')}<div class="dlgfoot">${favButton(g,true)}<button class="btn" data-act="refresh" ${busy?'disabled':''}>${icon('refresh')}${busy?'正在查询…':(nativeMode?'更新评分与封面':'查询最新评分')}</button>${nativeMode?nativeActions(g):""}</div><p class="notice" role="status">${esc(message)}</p>`)}
async function toggleFav(g){
 const on=!favorites.has(g.title);
 if(nativeMode){try{await pywebview.api.preference('favorites',g.title,on)}catch(e){nativeError(e);return}}
 if(on)favorites.add(g.title);else favorites.delete(g.title);
 save('favorites',[...favorites]);render();
 const current=games.find(item=>item.title===g.title);
 if(current&&$('#panel').open&&detailTitle===g.title)details(current);
}
async function refresh(g){if(nativeMode)return updateDesktopMetadata(g);if(busy)return;busy=true;details(g);let msg='本次没有取得匹配的评分。';
 try{const url='https://game-rating-lookup-api.holynova.workers.dev/api/ratings?q='+encodeURIComponent(g.title);const r=await fetch(url,{signal:AbortSignal.timeout(15000)});if(!r.ok)throw Error();const j=await r.json(),id=String(j.matched?.appid||'');let changed=false;
 const matches=id&&(g.appid?id===g.appid:[norm(g.zh),norm(g.title)].includes(norm(j.matched?.name)));
 if(matches&&validScore(j.steam?.score,100)){g.steam=j.steam.score;g.steamSource='Game Tier';g.count=j.steam.total;changed=true}
 const b=j.heybox;if(validScore(b?.score,10)&&((matches&&String(b.steamAppid||b.appid)===id)||[norm(g.title),norm(g.zh)].includes(norm(b.name)))){g.box=b.score;g.boxCount=b.ratingCount;g.boxAppid=b.steamAppid||b.appid||g.boxAppid;g.boxSource="Game Tier";changed=true}
 if(changed){const src=snapshot.games.find(v=>v.title===g.title)||extra.flatMap(e=>e.games).find(v=>v.title===g.title);if(src)Object.assign(src,{steam:g.steam,box:g.box,boxCount:g.boxCount,boxAppid:g.boxAppid,boxSource:g.boxSource,steamSource:g.steamSource,count:g.count});msg='已更新本次查询取得的评分。'}
 }catch{msg='评分服务暂时无法连接，可稍后重试。'}finally{busy=false;render();if($('#panel').open&&detailTitle===g.title)details(g,msg);else if($('#panel').open&&detailTitle){const other=games.find(v=>v.title===detailTitle);if(other)details(other)}}}
const excluded=/(?:unins|setup|redist|crash|install|dxweb|directx|vc_redist|trainer|修改器|卸载|\.part\d+|prereq|helper|reporter|launcherpatch|updater|service|cefprocess|dotnet)/i;
function importFolder(files){
 if(!files.length)return;
 const root=files[0].webkitRelativePath.split('/')[0];const buckets=new Map();
 for(const f of files){const parts=f.webkitRelativePath.split('/'),name=parts.at(-1);if(!/\.exe$/i.test(name)||excluded.test(parts.slice(1).join('/'))||parts.some(v=>/^(?:engine|plugins|tools?|support|__installer|_commonredist)$/i.test(v)))continue;
 const folder=parts.length>2?parts[1]:root;
 const known=snapshot.games.find(g=>g.paths.some(p=>fileName(p).toLowerCase()===name.toLowerCase()&&!/^(开始游戏|启动游戏|launcher|game)\.exe$/i.test(name)));
 const titleMatches=known?[]:snapshot.games.filter(g=>[norm(g.title),norm(g.zh)].includes(norm(folder)));
 const identified=known||(titleMatches.length===1?titleMatches[0]:null);
 const title=identified?.title||folder;
 const game=buckets.get(title)||{...(identified||{zh:folder,title:folder,genre:'待核对'}),candidate:true,paths:[]};game.paths.push(parts.join('\\'));buckets.set(title,game)}
 const existing=extra.find(e=>e.root===root);const record={root,games:[...buckets.values()],storage:spaceGroup([...buckets.values()],files,root)};if(existing)Object.assign(existing,record);else extra.push(record);
 if(!sourceRoots.includes(root))sourceRoots.push(root);
 disabled.delete(root);save('disabled',[...disabled]);save('extra',extra);scope=root;search='';rebuild();render();$('#panel').close();feedback(`已扫描 ${root}，找到 ${buckets.size} 组候选入口`)}
document.addEventListener('click',async e=>{const b=e.target.closest('button');if(!b)return;const d=b.dataset;
 if(d.act==='theme'){
  chosenTheme=document.documentElement.dataset.theme==='dark'?'light':'dark';
  save('theme',chosenTheme);applyTheme();b.outerHTML=themeButton();
  document.querySelector('[data-act=theme]').focus({preventScroll:true});
 }else if(d.scope!=null){scope=d.scope;render()}else if(d.detail!=null)details(games[+d.detail]);else if(d.fav!=null)toggleFav(games[+d.fav]);
 else if(d.copy!=null){const p=games.find(v=>v.title===detailTitle)?.paths[Number(d.copy)];try{await navigator.clipboard.writeText(p);$('.notice').textContent='已复制启动路径。'}catch{$('.notice').textContent='请选中路径后按 Ctrl+C 复制。'}}
 else if(d.act==='close')$('#panel').close();else if(d.act==='roots')rootsDialog();else if(d.act==='add')$('#folder').click();else if(d.act==='refresh')refresh(games.find(g=>g.title===detailTitle))});
document.addEventListener('input',e=>{if(e.target.id==='search'){search=e.target.value;if(e.isComposing)return;applySearch()}});
function applySearch(){render()}
document.addEventListener('compositionend',e=>{if(e.target.id==='search'){search=e.target.value;applySearch()}});
document.addEventListener('change',e=>{const t=e.target;if(t.name==='order'){order=t.value;save('order',order);render()}else if(t.id==='scopes'){scope=t.value;render()}else if(t.dataset.root!=null){const r=sourceRoots[+t.dataset.root];if(t.checked)disabled.delete(r);else disabled.add(r);save('disabled',[...disabled]);if(disabled.has(scope))scope='all';rebuild();render()}else if(t.id==='folder'){importFolder([...t.files]);t.value=''}});
$('#panel').addEventListener('click',e=>{if(e.target===$('#panel')){const r=e.target.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)e.target.close()}});
document.addEventListener('keydown',e=>{if($('#panel').open||e.isComposing||/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)||e.target.isContentEditable||e.ctrlKey||e.altKey||e.metaKey)return;
 if(e.key==='/' && $('#search')){e.preventDefault();$('#search').focus()}});
rebuild();
if(!nativeMode)render();
