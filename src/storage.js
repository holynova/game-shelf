'use strict';
const LIVE_ORIGIN='http://127.0.0.1:4186';
let usage=embeddedStorage, storageRoot='', storageKind='all', measuring=false, scanStatus='';
let activeView=new URL(location.href).searchParams.get('view')==='storage'?'storage':'gallery';
let shownEntries=[];
let archiveLimit=80;
function byteSize(bytes){
  if (!bytes) return '0 B';
  const units=['B','KiB','MiB','GiB','TiB'];
  const i=Math.min(units.length-1,Math.floor(Math.log(bytes)/Math.log(1024)));
  return (bytes/1024**i).toLocaleString('zh-CN',{maximumFractionDigits:i?1:0})+' '+units[i];
}
function spaceGroup(games, files, root) {
  const groups=new Map(),owners=new Map();
  for (const g of games) for(const path of g.paths){
    const top=path.split('\\')[1];
    if(!owners.has(top))owners.set(top,new Set());
    owners.get(top).add(g.title);
  }
  for(const file of files) {
    const key=file.webkitRelativePath.split('/')[1];
    groups.set(key,(groups.get(key)||0)+file.size);

  }
  return {path:root,basis:'logical',available:true,skipped:0,items:[...groups].map(([name,bytes])=>({name,bytes,titles:[...(owners.get(name)||[])],skipped:0})),measured:new Date().toISOString()};
}
function storageGroups(){
  return [...usage.roots,...extra.map(d=>d.storage||{path:d.root,available:false,items:[],basis:'logical',skipped:0})].filter(r=>!disabled.has(r.path));
}
function sumBytes(entries){return entries.reduce((n,item)=>n+item.bytes,0)}
const palettes=['#25445b','#a44932','#596748','#826135','#665178','#34726c','#495880','#844e62'];
function tileStyle(name){
 let hash=0;for(const c of name)hash=(hash*31+c.charCodeAt(0))|0;
 return palettes[(hash>>>0)%palettes.length];
}
// Recursively split near half the total bytes along the longer screen axis.
// The width times height of each leaf is proportional to its measured bytes.
function tiles(items,aspect){
 const leaves=[];
 function split(entries,total,x,y,w,h){
  if(entries.length===1){leaves.push({...entries[0],x,y,w,h});return}
  let first=entries[0].bytes,cut=1;
  while(cut<entries.length-1&&Math.abs(first+entries[cut].bytes-total/2)<Math.abs(first-total/2))first+=entries[cut++].bytes;
  const share=first/total;
  const horizontal=w*aspect>=h;
  const a=entries.slice(0,cut),b=entries.slice(cut);
  if(horizontal){split(a,first,x,y,w*share,h);split(b,total-first,x+w*share,y,w*(1-share),h)}
  else{split(a,first,x,y,w,h*share);split(b,total-first,x,y+h*share,w,h*(1-share))}
 }
 if(items.length)split(items,sumBytes(items),0,0,1,1);
 return leaves;
}
function measureDate(date){return date?new Date(date).toLocaleString('zh-CN',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit'}):''}
function storagePage(){
 const groups=storageGroups();
 if(storageRoot&&!groups.some(r=>r.path===storageRoot))storageRoot='';
 const chosen=groups.filter(r=>!storageRoot||r.path===storageRoot);
 const names=new Map(snapshot.games.concat(extra.flatMap(d=>d.games)).map(g=>[g.title,g.zh]));
 const entries=chosen.flatMap(r=>r.items.map(item=>({...item,root:r.path,logical:r.basis==='logical',title:item.titles.length?item.titles.map(t=>names.get(t)||t).join(' / '):item.name}))).sort((a,b)=>b.bytes-a.bytes);
 const total=sumBytes(entries),known=sumBytes(entries.filter(e=>e.titles.length));
 const archiveView=storageKind==='archives';
 const selected=archiveView?chosen.flatMap(r=>(usage.archiveVersion===1?r.archives||[]:[]).map(a=>({...a,root:r.path,
   logical:r.basis==='logical',title:a.title||fileName(a.name),titles:[],archive:true}))).sort((a,b)=>b.bytes-a.bytes):
   entries.filter(e=>storageKind==='all'||(storageKind==='known'?e.titles.length:!e.titles.length));
 shownEntries=selected.map((e,index)=>({...e,index}));
 const shareTotal=sumBytes(shownEntries),aspect=innerWidth<650?1.1:2.8;
 const chartEntries=archiveView?shownEntries.slice(0,80):shownEntries;
 const draw=tiles(chartEntries.filter(e=>e.bytes>0),aspect).map(t=>{
  const title=`${t.title} · ${byteSize(t.bytes)} · ${t.root}\\${t.name}`;
  return `<button class="tile" data-space="${t.index}" aria-label="${esc(title)}" title="${esc(title)}" style="left:${100*t.x}%;top:${100*t.y}%;width:${100*t.w}%;height:${100*t.h}%;--color:${tileStyle(t.name)}"><b>${esc(t.title)}</b><small>${byteSize(t.bytes)}</small></button>`;
 }).join('');
 const options=[['all','全部内容'],['known','已识别安装目录'],['other','其他内容'],['archives','未安装游戏包']];
 const logical=chosen.some(r=>r.basis==='logical'&&r.available);
 const missing=chosen.filter(r=>!r.available).map(r=>r.path);
 const skipped=chosen.reduce((n,r)=>n+r.skipped,0);
 const live=window.GAMEFOLIO_DESKTOP||location.origin===LIVE_ORIGIN;
 const refresh=live?`<button class="btn" data-act="measure" ${measuring?'disabled':''}>${icon('refresh')}${measuring?'正在测量…':'重新分析'}</button>`:window.GAMEFOLIO_DEMO?'':`<a class="btn" href="${LIVE_ORIGIN}/?view=storage">打开本机分析器 ${icon('arrow')}</a>`;
 const visibleRows=archiveView?shownEntries.slice(0,archiveLimit):shownEntries;
 const rows=visibleRows.map(e=>`<button class="size-row" data-space="${e.index}"><span class="swatch" style="background:${tileStyle(e.name)}"></span><span class="size-name"><b>${esc(e.title)}${e.parts>1?` · ${e.parts} 个分卷`:''}</b><small>${esc(e.root+'\\'+e.name)}</small></span><strong>${byteSize(e.bytes)}</strong><span class="percent">${shareTotal?(100*e.bytes/shareTotal).toFixed(1):'0'}%</span></button>`).join('');
 const scanArchives=live?`<button class="btn" data-act="scan-archives" ${measuring?'disabled':''}>${icon('search')}扫描压缩包</button>`:'';
 const stats=archiveView?[['候选游戏包',shownEntries.length+' 组'],['合计占用',byteSize(shareTotal)],['最大游戏包',byteSize(shownEntries[0]?.bytes||0)]]:
   [['目录合计',byteSize(total)],['已识别安装目录',byteSize(known)],['其他内容',byteSize(total-known)]];
 const emptyMessage=measuring?'正在扫描目录…':archiveView?'当前范围内未发现未安装游戏的候选包。':'当前筛选没有可绘制的空间数据。';
 return `${headerBar()}<main class="storage-wrap"><div class="sectionhead"><h1>空间分析</h1><span class="spacer"></span>${scanArchives}${refresh}</div>
 <div class="storage-filters">
 ${radioGroup('storage-root','分析目录',[['','全部启用目录'],...groups.map(r=>[r.path,r.path])],storageRoot)}
 ${radioGroup('storage-kind','内容类型',options,storageKind)}
 <small>${logical?'含浏览器导入的文件大小估算':'本机磁盘分配空间'} · ${esc(measureDate(usage.measured))}</small></div>
 <div class="storage-stats">${stats.map(([label,value])=>`<div><small>${label}</small><strong>${value}</strong></div>`).join('')}</div>
 <p class="hint">${archiveView?'已排除库内已识别游戏和常见资源包。同一目录的分卷合并计量，点击可查看位置。'+(shownEntries.length>80?'面积图显示最大的 80 组。':''):'方块面积表示占用大小，点击可查看路径。统计范围为选定目录。'}${skipped?` 已跳过 ${skipped} 个链接或无法读取的条目。`:''}${missing.length?` 未取得数据：${esc(missing.join('、'))}。`:''}</p>
 <p role="status" class="scan-status">${esc(scanStatus)}</p>${draw?`<div class="treemap" aria-label="空间占用矩形树图">${draw}</div>`:shownEntries.length?'':`<p class="empty">${emptyMessage}</p>`}
 <div class="storage-list">${rows}</div>${visibleRows.length<shownEntries.length?`<button class="btn" data-act="more-archives">显示更多（已显示 ${visibleRows.length} / ${shownEntries.length}）</button>`:''}</main>`;
}
function spaceDetails(index){
 const e=shownEntries[index];if(!e)return;
 detailTitle='';
 show(`<div class="dialoghead"><h2>${esc(e.title)}</h2>${closeBtn()}</div><p class="path">${esc(e.root+'\\'+e.name)}</p>
 <div class="ratings"><span>${e.logical?'文件大小':'磁盘占用'}</span><strong>${byteSize(e.bytes)}</strong></div>
 <p class="hint">${e.archive?(e.parts>1?`共扫描到 ${e.parts} 个分卷，显示合计占用。打开位置会选中上方所示分卷。`:'按扫描目录及文件特征判断为未安装游戏候选包。'):e.titles.length?'统计整个安装位置，包含其中的游戏文件和其他文件。':'该项位于扫描目录内，目前未关联到游戏。'}${e.skipped?` 跳过了 ${e.skipped} 个链接或无法读取的条目。`:''}</p>
 ${window.GAMEFOLIO_DESKTOP?`<div class="dlgfoot"><button class="btn" data-act="reveal-storage" data-base="${esc(e.root)}" data-item="${esc(e.name)}">${icon('folder')}在资源管理器中打开</button></div><p class="notice" role="status"></p>`:''}`);
}
async function remeasure(){
 if(measuring)return;
 measuring=true;scanStatus='正在读取本机游戏目录的文件大小…';render();
 try{
  if(window.GAMEFOLIO_DESKTOP){usage=await pywebview.api.analyze_space();scanStatus='本机目录的占用数据已更新。';return}
  const response=await fetch('/api/storage/refresh',{method:'POST',headers:{'X-Gamefolio':'storage'}});
  if(!response.ok)throw Error(response.status);
  usage=await response.json();scanStatus='本机目录的占用数据已更新。';
 }catch(error){scanStatus=String(error.message)==='409'?'另一窗口正在分析，请稍后重试。':'未能完成分析，已保留上次结果。'}
 finally{measuring=false;render()}
}
function changeView(view){
 activeView=view;const url=new URL(location);url.searchParams.delete('v');url.searchParams.set('view',view);
 try{history.replaceState(null,'',url)}catch{}render();window.scrollTo(0,0);
 if(window.GAMEFOLIO_DESKTOP&&view==='storage'&&!measuring&&(usage.archiveVersion!==1||snapshot.roots.some(root=>!usage.roots.some(r=>r.path===root))))remeasure();
}
document.addEventListener('click',async e=>{
 const b=e.target.closest('button');if(!b)return;
 if(b.dataset.switch)changeView(b.dataset.switch);
 if(b.dataset.space!=null)spaceDetails(Number(b.dataset.space));
 if(b.dataset.act==='measure')remeasure();
 if(b.dataset.act==='scan-archives'){storageKind='archives';archiveLimit=80;remeasure()}
 if(b.dataset.act==='more-archives'){
   const offset=document.querySelector('.storage-wrap').scrollTop;
   archiveLimit+=80;render();document.querySelector('.storage-wrap').scrollTop=offset;
 }
 if(b.dataset.act==='reveal-storage'){
   try{await pywebview.api.reveal_storage(b.dataset.base,b.dataset.item)}
   catch(error){nativeError(error)}
 }
});
document.addEventListener('change',e=>{
 if(e.target.name==='storage-root'){storageRoot=e.target.value;archiveLimit=80;render()}
 if(e.target.name==='storage-kind'){storageKind=e.target.value;archiveLimit=80;render()}
});
if(location.origin===LIVE_ORIGIN){
 fetch('/storage.json',{cache:'no-store'}).then(r=>r.ok?r.json():null).then(data=>{
  if(data&&new Date(data.measured)>new Date(usage.measured)){usage=data;if(activeView==='storage')render()}
 }).catch(()=>{});
}
