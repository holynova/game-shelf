'use strict';
let nativeBusy=false, gameStarting=false, scanState=null;
const pendingLookup=new Set();
function applyLibrary(data,source='update'){
 if(!data)return;
 const initial=source==='initial';
 snapshot.lastScanAt=data.lastScanAt;
 if(initial){
  disabled.clear();data.disabled.forEach(value=>disabled.add(value));
  favorites.clear();data.favorites.forEach(value=>favorites.add(value));
 }else{
  // Local actions can finish while a large scan response is crossing the bridge.
  for(const root of disabled)if(!data.roots.includes(root))disabled.delete(root);
  const previous=new Map(snapshot.games.map(game=>[game.title,game]));
  for(const game of data.games){
   const old=previous.get(game.title);
   if(old&&old.lastOpened>game.lastOpened){
    game.lastOpened=old.lastOpened;
    const preferred=old.entries.find(entry=>entry.preferred);
    if(preferred)game.entries.forEach(entry=>entry.preferred=entry.id===preferred.id);
   }
  }
 }
 const unchanged=source==='auto'&&snapshot.games.length&&JSON.stringify(snapshot.games)===JSON.stringify(data.games);
 snapshot.roots=data.roots;snapshot.games=data.games;snapshot.offline=data.offline;
 sourceRoots.splice(0,sourceRoots.length,...data.roots);
 Object.assign(art,data.images);
 if(initial||data.storage.measured>=usage.measured)usage=data.storage;
 if(!['all','fav',...data.roots].includes(scope)||disabled.has(scope))scope='all';
 if(!unchanged){rebuild();render()}
 refreshGameDialog();
}
function refreshGameDialog(){
 // Dialog controls refer to positions in games, which may have changed.
 if($('#panel').open&&detailTitle){
  const current=games.find(g=>g.title===detailTitle);
  if(!current)$('#panel').close();
  else if($('#panel [data-locate]'))entryPicker(current,$('#panel').dataset.missing==='true');
  else details(current,$('#panel .notice')?.textContent);
 }
}
let enriching=false;
const attempted=new Set();
function coverPending(game){
 return !art[game.cover]&&(pendingLookup.has(game.title)||(game.needsLookup&&!attempted.has(game.title)));
}
function desktopGalleryStatus(list){
 const count=list.filter(coverPending).length;
 return `${snapshot.games.length?'':'<div data-scan-region hidden></div>'}${count?`<p class="cover-status" role="status">正在补齐游戏封面 · 剩余 ${count} 款</p>`:''}`;
}
function desktopEmpty(){
 if(sourceRoots.length)return nativeBusy?'':empty();
 return nativeBusy?'':`<div class="empty"><p>选择游戏所在的目录，开始扫描本地游戏。</p><button class="btn primary" data-native="add">${icon('plus')}添加游戏目录</button></div>`;
}
async function scheduleLookup(){
 if(enriching||nativeBusy)return;
 enriching=true;
 try{
  while(!nativeBusy){
   const game=snapshot.games.find(g=>g.needsLookup&&!attempted.has(g.title)&&!pendingLookup.has(g.title));
   if(!game)break;
   attempted.add(game.title);
   pendingLookup.add(game.title);
   try{
    const result=await pywebview.api.refresh_metadata(game.title);
    const updated=result.library.games.find(g=>g.title===game.title);
    const current=snapshot.games.find(g=>g.title===game.title);
    if(updated&&current){
     Object.assign(current,updated);Object.assign(art,result.library.images);
    }
   }catch{ /* Manual refresh remains available from the game details. */ }
   finally{
    pendingLookup.delete(game.title);
    rebuild();render();
   }
  }
 }finally{enriching=false}
}
function desktopCard(game,duplicate){
 const index=ix(game),name=esc(game.zh);
 const image=artTag(game.cover,'cover-image');
 const note=image?'封面载入中':coverPending(game)?'正在查找封面':'';
 const artwork=`<span class="poster-placeholder" aria-hidden="true"><span class="folio">${name}</span><span class="cover-note">${note}</span></span>${image}`;
 return `<article class="card native-card"><button class="poster${coverClass(game)}" data-play="${index}" aria-label="启动 ${name}">${artwork}${duplicate}<span class="play-hint">▶ 启动游戏</span></button>
 <button class="game-details" aria-label="${name} · 详情" title="游戏详情" data-detail="${index}"><h3>${name}</h3><span aria-hidden="true">···</span></button>${ratings(game)}</article>`;
}
for(const type of ['load','error']){
 document.addEventListener(type,event=>{
  const image=event.target;
  if(!image.matches?.('.poster .cover-image'))return;
  const placeholder=image.previousElementSibling;
  if(type==='load'){
   image.classList.add('is-ready');
   placeholder.hidden=true;
  }else{
   placeholder.querySelector('.cover-note').textContent='封面暂不可用';
  }
 },true);
}
function paintScanProgress(){
 const note=$('.scan-note');
 if(note)note.hidden=!scanState||!snapshot.games.length||scanState.phase==='picking';
 for(const region of document.querySelectorAll('[data-scan-region]')){
  region.hidden=!scanState;
  if(!scanState){region.replaceChildren();continue}
  if(!region.firstElementChild){
   region.innerHTML='<div class="scan-status"><div class="scan-heading" role="status"></div><progress aria-label="扫描游戏目录"></progress><div class="scan-path"></div><div class="scan-counts"></div></div>';
  }
  const {phase,root,index,total,path,folders,executables,games:found}=scanState;
  const title={picking:'请选择游戏目录',starting:'正在准备扫描…',walking:`正在扫描游戏目录（${index} / ${total}）`,
               matching:`正在识别游戏（${index} / ${total}）`,finishing:'正在整理游戏库…'}[phase];
  const heading=region.querySelector('.scan-heading');
  if(heading.textContent!==title)heading.textContent=title;
  region.querySelector('progress').hidden=phase==='picking';
  const location=region.querySelector('.scan-path');
  location.textContent=path||((phase==='walking'||phase==='matching')?root:'');
  location.title=location.textContent;
  region.querySelector('.scan-counts').textContent=folders==null?'':`已访问 ${folders} 个文件夹 · 发现 ${executables} 个候选 EXE · 已识别 ${found} 款游戏`;
 }
}
async function trackScan(operation){
 let active=true;
 async function poll(){
  try{
   const progress=await pywebview.api.scan_progress();
   if(active&&progress){scanState=progress;paintScanProgress()}
  }catch{ /* The scan result still reports success or failure. */ }
  if(active)setTimeout(poll,300);
 }
 void poll();
 try{return await operation()}
 finally{active=false;scanState=null;paintScanProgress()}
}
function desktopRoots(message=''){
 detailTitle='';
 if(nativeBusy)message='关闭此窗口后，扫描会在后台继续。';
 else if(!message&&sourceRoots.length&&snapshot.lastScanAt){
  message=`上次全库扫描 · ${measureDate(snapshot.lastScanAt*1000)} · 满 6 小时后，下次启动时自动更新`;
 }
 const rows=sourceRoots.map((path,i)=>`<div class="rootline"><label><input type="checkbox" data-drive="${i}" ${disabled.has(path)?'':'checked'}> <span class="path">${esc(path)}</span></label><span class="spacer"></span>${snapshot.offline?.includes(path)?'<small>目录离线</small>':''}<button class="smallbtn" data-forget="${i}" ${nativeBusy?'disabled':''}>移出库</button></div>`).join('');
 show(`<div class="dialoghead"><h2>游戏目录</h2>${closeBtn()}</div>${rows||'<p class="hint">添加游戏所在的目录后，就能在收藏馆里看到它们。</p>'}<div data-scan-region hidden></div><div class="dlgfoot"><button class="btn primary" data-native="add" ${nativeBusy?'disabled':''}>${icon('plus')}添加目录</button><button class="btn" data-native="scan" ${nativeBusy||!sourceRoots.length?'disabled':''}>${icon('refresh')}重新扫描</button></div><p class="notice" role="status">${esc(message)}</p>`);
 paintScanProgress();
}
function nativeActions(game){
 return `<button class="btn" data-choose="${ix(game)}">设置启动入口</button><button class="btn" data-replace="${ix(game)}">更换封面</button>`;
}
function entryPicker(game,missing=false){
 detailTitle=game.title;
 $('#panel').dataset.missing=String(missing);
 const list=game.entries.filter(e=>game.paths.includes(e.path));
 show(`<div class="dialoghead"><div><h2>${missing?'启动文件已失效':'选择启动入口'}</h2><small>${esc(game.zh)}</small></div>${closeBtn()}</div><p class="hint">${missing?'请重新定位游戏 EXE，或重新扫描游戏目录。':'选择一个入口启动。游匣会记住你的选择，以后点击封面直接运行。'}</p>${list.map(e=>`<div class="rootline"><span class="path">${esc(e.path)}${e.preferred?' · 默认':''}</span><span class="spacer"></span><button class="btn" data-entry="${esc(e.id)}">启动</button></div>`).join('')}
 <div class="dlgfoot"><button class="btn" data-locate="${ix(game)}" ${nativeBusy?'disabled':''}>${icon('folder')}重新定位 EXE</button><button class="btn" data-native="scan" ${nativeBusy?'disabled':''}>重新扫描</button></div><p class="notice" role="status">${nativeBusy?'正在后台扫描，完成后可重新定位。':''}</p>`);
}
function nativeError(error){
 const message=String(error?.message||error||'操作失败。');
 const notice=$('#panel[open] .notice');
 if(notice)notice.textContent=message;else feedback(message);
}
async function runGame(game,entry=null){
 if(gameStarting||!game)return;
 gameStarting=true;
 try{
  const result=await pywebview.api.run_game(game.title,entry);
  if(result.choose||result.missing){
   const current=games.find(item=>item.title===game.title);
   if(current)entryPicker(current,Boolean(result.missing));
   else feedback('游戏已从当前列表移出。');
  }
  else if(result.started){
   const current=snapshot.games.find(item=>item.title===game.title);
   if(current){
    current.lastOpened=result.lastOpened;
    current.entries.forEach(e=>e.preferred=e.id===result.entry);
   }
   rebuild();
   if($('#panel').open)$('#panel').close();
   if(order==='recent')render();
   feedback(`已启动 ${game.zh}`);
  }
 }catch(e){nativeError(e)}finally{gameStarting=false}
}
async function nativeDirectory(action,index){
 if(nativeBusy)return;
 const automatic=action==='auto';
 nativeBusy=true;scanState={phase:action==='add'?'picking':'starting'};
 if(!automatic)desktopRoots();
 else if(snapshot.games.length)paintScanProgress();
 else render();
 let message='';
 let result;
 try{
  const api=pywebview.api;
  result=await trackScan(()=>action==='add'?api.add_directory():action==='forget'?api.forget_directory(sourceRoots[index]):api.scan_library(automatic));
  if(result&&(!automatic||result.offline.length))message=scanSummary(result);
 }catch(e){message=automatic?'后台扫描失败，已保留上次的游戏库。可在目录管理中重试。':String(e.message||e)}
 finally{
  nativeBusy=false;
  if(result)applyLibrary(result,action);
  else{render();refreshGameDialog()}
  if($('#panel[open] [data-scan-region]'))desktopRoots(message);
  else if(message)feedback(message);
  scheduleLookup();
 }
}
function scanSummary(data){
 const offline=data.offline.length;
 return `扫描完成 · 共 ${data.games.length} 款游戏${offline?` · ${offline} 个目录离线`:''}`;
}
async function updateDesktopMetadata(game){
 if(pendingLookup.has(game.title))return;
 const title=game.title;
 pendingLookup.add(title);busy=true;details(game,'正在查询评分与封面…');
 try{
  const result=await pywebview.api.refresh_metadata(game.title);
  attempted.add(title);
  applyLibrary(result.library);
  game=games.find(g=>g.title===game.title);
  if(game&&$('#panel').open&&detailTitle===game.title){busy=false;details(game,result.updated?'已更新资料。':'本次未取得匹配结果，已保留原资料。')}
 }catch(e){nativeError(e)}
 finally{
  pendingLookup.delete(title);busy=false;render();scheduleLookup();
  const button=$('#panel [data-act=refresh]');
  if(button){button.disabled=false;button.textContent='更新评分与封面'}
 }
}
document.addEventListener('click',async event=>{
 const node=event.target.closest('button');if(!node)return;
 const d=node.dataset;
 try{
  if(d.play!=null)return await runGame(games[+d.play]);
  if(d.entry)return await runGame(games.find(g=>g.title===detailTitle),d.entry);
  if(d.native||d.forget!=null)return await nativeDirectory(d.native||'forget',+d.forget);
  if(d.choose!=null)return entryPicker(games[+d.choose]);
  if(d.locate!=null||d.replace!=null){
   const title=games[Number(d.locate??d.replace)]?.title;if(!title)return;
   const data=d.locate!=null?await pywebview.api.select_launcher(title):await pywebview.api.choose_cover(title);
   if(data){applyLibrary(data);details(games.find(g=>g.title===title),d.locate!=null?'默认启动入口已更新。':'封面已更新。')}
  }
 }catch(e){nativeError(e)}
});
document.addEventListener('change',async event=>{
 if(event.target.dataset.drive==null)return;
 const root=sourceRoots[+event.target.dataset.drive];
 try{await pywebview.api.preference('disabled',root,!event.target.checked);
  if(event.target.checked)disabled.delete(root);else disabled.add(root);if(disabled.has(scope))scope='all';rebuild();render()}
 catch(e){nativeError(e);desktopRoots()}
});
async function startDesktop(){
 let cached;
 try{
  cached=await pywebview.api.load_library();
  applyLibrary(cached,'initial');
 }catch(e){
  $('#stage').innerHTML=`<main class="wrap"><h1>无法读取本地游戏库</h1><p>${esc(e.message||e)}</p><button class="btn" onclick="startDesktop()">重试</button></main>`;
  return;
 }
 if(cached.scanDue)await nativeDirectory('auto');
 else scheduleLookup();
}
if(window.pywebview?.api)startDesktop();else window.addEventListener('pywebviewready',startDesktop,{once:true});
