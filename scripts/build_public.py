"""Build the public demo exclusively from the example catalog and synthetic storage totals."""
import base64
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / 'dist'
DIST.mkdir(exist_ok=True)
def read(name):
    return (ROOT/name).read_text(encoding='utf8')

version = json.loads(read('package.json'))['version']
repo = 'https://github.com/holynova/game-shelf'
catalog = json.loads(read('catalog.json'))
root = '示例游戏库'
catalog['roots'] = [root]
art = {}
items = []
for index, game in enumerate(catalog['games']):
    name = game['cover']
    art[name] = 'data:image/webp;base64,' + base64.b64encode((ROOT/'assets'/name).read_bytes()).decode()
    game['paths'] = [f"{root}\\{game['zh']}\\{exe}" for exe in game['paths']]
    items.append(dict(name=game['zh'], bytes=(index+2)*430_080_000, titles=[game['title']], skipped=0))
package = dict(title='星河漫游',name='下载\\星河漫游.7z.001',bytes=3*1024**3,parts=3)
items.append(dict(name='下载',bytes=package['bytes'],titles=[],skipped=0))
storage = dict(measured='',archiveVersion=1,roots=[dict(path=root,basis='logical',items=items,archives=[package],available=True,skipped=0)])
def embed(data):
    return json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
installer_url = f'{repo}/releases/download/v{version}/Gamefolio-{version}-Windows-x64'
banner = f'''<div class="public-bar"><span><b>Windows 桌面版</b> <span>v{version} · 网页示例库</span></span><nav aria-label="发布信息"><a href="{repo}">GitHub</a><a href="{installer_url}-Setup.exe">离线安装包</a><a class="download" href="{installer_url}-Online-Setup.exe">下载轻量版 · x64</a></nav></div>'''
style = '''body{height:100dvh;display:grid;grid-template-rows:auto minmax(0,1fr)}#stage{height:100%;min-height:0}.public-bar{background:var(--surface);color:var(--muted);padding:7px clamp(12px,2vw,28px);border-bottom:1px solid var(--rule);display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;font-size:12px}.public-bar b{color:var(--ink);margin-right:5px}.public-bar nav{display:flex;align-items:center;gap:14px}.public-bar a{color:var(--control-ink)}.public-bar .download{padding:5px 10px;border-radius:4px;background:var(--brand);color:white;text-decoration:none;font-weight:600}'''
page=read('src/shell.html').replace('/*STYLE*/',read('src/ui.css')+style)
page=page.replace('<body>','<body>'+banner).replace('</head>','<meta name="description" content="游匣 Windows 游戏管理器。浏览封面收藏馆，查看小黑盒评分、游戏占用和未安装游戏包。"><link rel="icon" href="/favicon.svg"><script defer src="https://cloud.umami.is/script.js" data-website-id="e01c9f78-4607-4e60-b01c-77c8190b12b4"></script></head>')
page=page.replace('/*SNAPSHOT*/',embed(catalog)).replace('/*ART*/',embed(art)).replace('/*STORAGE*/',embed(storage))
page=page.replace('/*SPACEAPP*/','window.GAMEFOLIO_DEMO=true;\n'+read('src/storage.js')).replace('/*APP*/',read('src/app.js'))
(DIST/'index.html').write_text(page,encoding='utf8')
(DIST/'favicon.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="6" fill="#a63821"/><path d="m5 10 9-3v15l-9 3zm13 0 9-3v15l-9 3z" fill="none" stroke="#fff6e6" stroke-width="2.4"/></svg>',encoding='utf8')
