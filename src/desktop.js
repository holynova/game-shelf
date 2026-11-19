'use strict';
let nativeBusy=false, gameStarting=false, pendingLookup=new Set();
function applyLibrary(data){
 if(!data)return;
 snapshot.roots=data.roots;snapshot.games=data.games;snapshot.offline=data.offline;
 sourceRoots.splice(0,sourceRoots.length,...data.roots);
 disabled.clear();data.disabled.forEach(value=>disabled.add(value));
 favorites.clear();data.favorites.forEach(value=>favorites.add(value));
 Object.assign(art,data.images);
 usage=data.storage;
 if(!['all','fav',...data.roots].includes(scope)||disabled.has(scope))scope='all';
 rebuild();render();
 scheduleLookup();
}
let enriching=false;
const attempted=new Set();
async function scheduleLookup(){
 if(enriching)return;
 enriching=true;
 try{
  for(;;){
   const game=snapshot.games.find(g=>g.needsLookup&&!attempted.has(g.title)&&!pendingLookup.has(g.title));
   if(!game)break;
   attempted.add(game.title);
   try{
    const result=await pywebview.api.refresh_metadata(game.title);
    const updated=result.library.games.find(g=>g.title===game.title);
    const current=snapshot.games.find(g=>g.title===game.title);
    if(!updated||!current)continue;
    Object.assign(current,updated);Object.assign(art,result.library.images);
    const input=$('#search'),focused=input&&document.activeElement===input;
    const cursor=focused?input.selectionStart:0;
    rebuild();render();
    if(focused&&$('#search')){$('#search').focus();$('#search').setSelectionRange(cursor,cursor)}
   }catch{ /* Manual refresh remains available from the game details. */ }
  }
 }finally{enriching=false}
}
function desktopCard(game,artwork,duplicate){
 const index=ix(game),name=esc(game.zh);
 return `<article class="card native-card"><button class="poster${coverClass(game)}" data-play="${index}" aria-label="启动 ${name}">${artwork}${duplicate}<span class="play-hint">▶ 启动游戏</span></button>
 <button class="game-details" aria-label="${name} · 详情" title="游戏详情" data-detail="${index}"><h3>${name}</h3><span aria-hidden="true">···</span></button>${ratings(game)}</article>`;
}
function desktopRoots(){
 detailTitle='';
 const rows=sourceRoots.map((path,i)=>`<div class="rootline"><label><input type="checkbox" data-drive="${i}" ${disabled.has(path)?'':'checked'} ${nativeBusy?'disabled':''}> <span class="path">${esc(path)}</span></label><span class="spacer"></span>${snapshot.offline?.includes(path)?'<small>目录离线</small>':''}<button class="smallbtn" data-forget="${i}" ${nativeBusy?'disabled':''}>移出库</button></div>`).join('');
 show(`<div class="dialoghead"><h2>游戏目录</h2>${closeBtn()}</div>${rows||'<p class="hint">添加游戏所在的目录后，就能在收藏馆里看到它们。</p>'}<div class="dlgfoot"><button class="btn primary" data-native="add" ${nativeBusy?'disabled':''}>${icon('plus')}添加目录</button><button class="btn" data-native="scan" ${nativeBusy?'disabled':''}>${icon('refresh')}${nativeBusy?'正在读取…':'重新扫描'}</button></div><p class="notice" role="status"></p>`);
}
function nativeActions(game){
 return `<button class="btn" data-choose="${ix(game)}">设置启动入口</button><button class="btn" data-replace="${ix(game)}">更换封面</button>`;
}
function entryPicker(game,missing=false){
 detailTitle=game.title;
 const list=game.entries.filter(e=>game.paths.includes(e.path));
 show(`<div class="dialoghead"><div><h2>${missing?'启动文件已失效':'选择启动入口'}</h2><small>${esc(game.zh)}</small></div>${closeBtn()}</div><p class="hint">${missing?'请重新定位游戏 EXE，或重新扫描游戏目录。':'选择一个入口启动。游匣会记住你的选择，以后点击封面直接运行。'}</p>${list.map(e=>`<div class="rootline"><span class="path">${esc(e.path)}${e.preferred?' · 默认':''}</span><span class="spacer"></span><button class="btn" data-entry="${esc(e.id)}">启动</button></div>`).join('')}
 <div class="dlgfoot"><button class="btn" data-locate="${ix(game)}">${icon('folder')}重新定位 EXE</button><button class="btn" data-native="scan">重新扫描</button></div><p class="notice" role="status"></p>`);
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
  if(result.choose||result.missing)entryPicker(game,Boolean(result.missing));
  else if(result.started){
   game.entries.forEach(e=>{if(entry)e.preferred=e.id===entry});
   const current=snapshot.games.find(item=>item.title===game.title);
   if(current)current.lastOpened=result.lastOpened;
   rebuild();
   if($('#panel').open)$('#panel').close();
   if(order==='recent')render();
   feedback(`已启动 ${game.zh}`);
  }
 }catch(e){nativeError(e)}finally{gameStarting=false}
}
async function nativeDirectory(action,index){
 if(nativeBusy)return;nativeBusy=true;desktopRoots();
 try{
  const api=pywebview.api;
  const result=action==='scan'?await api.load_library():action==='add'?await api.add_directory():await api.forget_directory(sourceRoots[index]);
  applyLibrary(result);
  if(result)feedback(`游戏库已更新，共 ${games.length} 款`);
 }catch(e){feedback(String(e.message||e))}finally{nativeBusy=false;if($('#panel').open)desktopRoots()}
}
async function updateDesktopMetadata(game){
 if(pendingLookup.has(game.title))return;
 pendingLookup.add(game.title);busy=true;details(game,'正在查询评分与封面…');
 try{
  const result=await pywebview.api.refresh_metadata(game.title);
  applyLibrary(result.library);
  game=games.find(g=>g.title===game.title);
  if(game&&$('#panel').open&&detailTitle===game.title){busy=false;details(game,result.updated?'已更新资料。':'本次未取得匹配结果，已保留原资料。')}
 }catch(e){nativeError(e)}finally{pendingLookup.delete(game?.title);busy=pendingLookup.size>0;if(!busy){const b=$('#panel [data-act=refresh]');if(b){b.disabled=false;b.textContent='更新评分与封面'}}}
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
 try{applyLibrary(await pywebview.api.load_library())}
 catch(e){$('#stage').innerHTML=`<main class="wrap"><h1>无法读取本地游戏库</h1><p>${esc(e.message||e)}</p><button class="btn" onclick="startDesktop()">重试</button></main>`}
}
if(window.pywebview?.api)startDesktop();else window.addEventListener('pywebviewready',startDesktop,{once:true});
