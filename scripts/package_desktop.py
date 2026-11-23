"""Build the desktop UI or the complete Windows portable folder."""
import argparse
import base64
import json
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw

ROOT=Path(__file__).resolve().parents[1]
UI=ROOT/'build'/'desktop-ui'
UI.mkdir(parents=True,exist_ok=True)

def read(name):
    return (ROOT/name).read_text(encoding='utf8')

def prepare(public):
    catalog=ROOT/"catalog.json" if public or not (ROOT/"snapshot.json").exists() else ROOT/"snapshot.json"
    data=json.loads(catalog.read_text(encoding="utf8"))
    images={g.get(key) for g in data["games"] for key in ("cover","hero")}
    (UI/"snapshot.json").write_bytes(catalog.read_bytes())
    html=read('src/shell.html')
    assets={p.name:'data:image/webp;base64,'+base64.b64encode(p.read_bytes()).decode()
            for p in (ROOT/'assets').glob('*.webp') if p.name in images}
    html=html.replace('/*STYLE*/',read('src/ui.css')).replace('/*ART*/',json.dumps(assets))
    html=html.replace('/*SNAPSHOT*/','{"roots":[],"games":[]}').replace('/*STORAGE*/','{"roots":[],"measured":""}')
    html=html.replace('<head>',"""<head><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval'; style-src 'unsafe-inline'; img-src data:; connect-src 'none'; frame-src 'none'; form-action 'none'; base-uri 'none'">""")
    html=html.replace('<div id="stage"></div>','<div id="stage"><main class="wrap"><h1>游匣 Gamefolio</h1><p role="status">正在读取本地游戏库…</p></main></div>')
    html=html.replace('/*SPACEAPP*/','window.GAMEFOLIO_DESKTOP=true;\n'+read('src/storage.js')).replace('/*APP*/',read('src/app.js')+'\n'+read('src/desktop.js'))
    (UI/'desktop.html').write_text(html,encoding='utf8')
    icon=Image.new('RGBA',(256,256),(0,0,0,0))
    draw=ImageDraw.Draw(icon)
    draw.rounded_rectangle((0,0,255,255),radius=48,fill='#a63821')
    for x,y in ((42,78),(137,70)):
        draw.line([(x,y),(x+64,y-20),(x+64,y+86),(x,y+108),(x,y)],fill='#fff6e6',width=13,joint='curve')
    icon.save(UI/'gamefolio.ico',sizes=[(s,s) for s in (16,24,32,48,64,128,256)])

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--ui-only',action='store_true')
    parser.add_argument('--public',action='store_true',help='Use the sample catalog and an empty library on first launch')
    parser.add_argument('--distpath',type=Path,default=ROOT/'release',help='Destination for the Windows application folder')
    args=parser.parse_args()
    prepare(args.public)
    if not args.ui_only:
        subprocess.run([sys.executable,'-m','PyInstaller','--noconfirm','--onedir','--windowed',
            '--name','Gamefolio','--icon',str(UI/'gamefolio.ico'),'--add-data',str(UI/'desktop.html')+';.',
            '--add-data',str(UI/'gamefolio.ico')+';.','--add-data',str(UI/'snapshot.json')+';.',
            '--distpath',str(args.distpath.resolve()),'--workpath',str(ROOT/'build'/'bundle'),
            '--specpath',str(ROOT/'build'),'--exclude-module','pywinauto','--exclude-module','tkinter',
            str(ROOT/'desktop_app.py')],cwd=ROOT,check=True)
