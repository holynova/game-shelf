"""Resolve desktop artwork from installation metadata and verified store identities."""
import io
import json
import re
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

from PIL import Image
from desktop_library import normalized

VERSION_SUFFIX = re.compile(r'[\s._(\[-]+(?:v(?:er(?:sion)?)?\.?\s*\d|build\s*\d).*$',re.I)
GENERIC_NAMES = {'game','launcher','start','play','启动游戏','开始游戏'}
# Confirmed developer/product pairs from Unity app.info, narrowed by install title.
KNOWN_INSTALLS = {
    ('fhuor','storytaco','milkgame'): ('3021100','Five Hearts Under One Roof'),
    ('cardsurvivaltropicalisland','winterspringgames','cardsurvivaltropicalisland'):
        ('1694420','Card Survival: Tropical Island'),
}

def read(url, maximum=6_000_000):
    with urlopen(Request(url,headers={'User-Agent':'Gamefolio/1.0'}),timeout=9) as r:
        data=r.read(maximum+1)
    if len(data)>maximum: raise ValueError('响应过大')
    return data

def request_json(url):
    try:
        data=json.loads(read(url))
        return data if isinstance(data,dict) else {}
    except (ValueError,OSError):
        return {}

def small_text(path):
    try:
        if path.stat().st_size<=128_000:
            return path.read_text(encoding='utf-8-sig').strip()
    except (OSError,UnicodeError):
        pass
    return ''

def thumb(stream):
    with Image.open(stream) as im:
        im.thumbnail((540,810))
        out=io.BytesIO()
        im.convert('RGB').save(out,'WEBP',quality=86)
        return out.getvalue()

def clean_name(name):
    return VERSION_SUFFIX.sub('',name or '').strip().replace('_',' ').replace('.',' ')

def console_art(folder,title,roots):
    # PS layouts place sce_sys beside the launcher or beneath a product-code folder.
    candidates=[]
    patterns=('sce_sys',) if folder in roots else ('sce_sys','*/sce_sys','*/PPSA*/sce_sys','*/CUSA*/sce_sys')
    for pattern in patterns:
        for path in folder.glob(pattern):
            if path in candidates or not (path/'icon0.png').is_file(): continue
            candidates.append(path)
    matches=[]
    for path in candidates:
        try:
            params=json.loads(small_text(path/'param.json') or '{}').get('localizedParameters',{})
            labels=[v['titleName'] for v in params.values() if isinstance(v,dict) and v.get('titleName')]
            identities={normalized(n) for n in labels}
            parent_name=normalized(title)
            compatible=any(parent_name in (n,n+'remake') for n in identities)
            if not compatible and (identities or len(candidates)!=1 or folder in roots): continue
            zh=(params.get('zh-Hans') or params.get('zh-Hant') or {}).get('titleName')
            english=(params.get('en-US') or params.get('en-GB') or {}).get('titleName')
            matches.append((path,zh or english or title,english or title))
        except (OSError,ValueError,TypeError,AttributeError):
            continue
    if len(matches)==1:
        path,display,english=matches[0]
        try:
            return dict(zh=display,storeTitle=english,coverSource='安装包游戏图'),thumb(path/'icon0.png')
        except (ValueError,OSError):
            pass
    return None

def installed_hints(game,roots):
    title=clean_name(game.get('storeTitle') or game['title'])
    aliases=[title,clean_name(game.get('zh'))]
    ids=set()
    confirmed=None
    for exe in map(Path,game.get('paths',[])):
        folder=exe.parent
        console=console_art(folder,title,roots)
        if console:return aliases,None,console,None
        unity=folder/(exe.stem+'_Data')
        info=small_text(unity/'app.info').splitlines()
        if len(info)>=2:
            aliases.append(clean_name(info[1]))
            signature=(normalized(clean_name(game['title'])),normalized(info[0]),normalized(info[1]))
            if signature in KNOWN_INSTALLS:
                confirmed=KNOWN_INSTALLS[signature]
                aliases.insert(0,confirmed[1])
        if normalized(exe.stem) not in GENERIC_NAMES:
            aliases.append(clean_name(exe.stem))
        for location in (folder,folder/'steam_settings',unity/'Plugins/x86_64/steam_settings'):
            value=small_text(location/'steam_appid.txt')
            if value.isascii() and value.isdecimal() and value not in ('0','480'):
                ids.add(value)
    aliases=list(dict.fromkeys(n for n in aliases if n and normalized(n) not in GENERIC_NAMES))
    return aliases,(ids.pop() if len(ids)==1 else None),None,confirmed

def store_items(ids):
    query=dict(ids=[dict(appid=int(i)) for i in ids],context=dict(language='english',country_code='US'),
               data_request=dict(include_assets=True,include_reviews=True))
    response=request_json('https://api.steampowered.com/IStoreBrowseService/GetItems/v1/?input_json='+
                          quote(json.dumps(query,separators=(',',':'))))
    return response.get('response',{}).get('store_items',[])

def verified_item(ids,names,known):
    ids={str(i) for i in ids if re.fullmatch('[1-9][0-9]{0,9}',str(i or ''))}
    if not ids:return None
    matches=[i for i in store_items(ids) if str(i.get('appid')) in ids and i.get('type')==0
             and (str(i['appid'])==known or normalized(i.get('name','')) in names)]
    return matches[0] if len(matches)==1 else None

def lookup(game,roots=()):
    aliases,hint,console,confirmed=installed_hints(game,set(map(Path,roots)))
    changes,artwork=console or ({},None)
    if console:
        aliases=list(dict.fromkeys([changes['storeTitle'],changes['zh'],*aliases]))
    names={normalized(n) for n in aliases}
    data=request_json('https://game-rating-lookup-api.holynova.workers.dev/api/ratings?q='+quote(aliases[0] if aliases else game['title']))
    known=confirmed[0] if confirmed else str(game.get('appid') or '')
    match=data.get('matched') or {}
    item=verified_item([known] if known else [hint,match.get('appid')],names,known)
    if not item and confirmed:
        item={'appid':known,'name':confirmed[1]}
    if not item and not known and not console:
        for alias in aliases:
            hits=request_json('https://store.steampowered.com/api/storesearch/?cc=us&l=english&term='+quote(alias)).get('items',[])
            ids={h.get('id') for h in hits if normalized(h.get('name','')) in names}
            item=verified_item(ids,names,known)
            if item:break
    appid=str(item['appid']) if item else known
    if item:
        changes.update(appid=appid,storeTitle=item['name'])
        if not console and (game.get('candidate') or game['title']==game.get('zh')):
            changes['zh']=(match['name'] if str(match.get('appid'))==appid and match.get('name') else item['name']).strip()
        summary=item.get('reviews',{}).get('summary_filtered') or {}
        if summary.get('review_count'):
            changes.update(steam=summary['percent_positive'],count=summary['review_count'],steamSource='Steam 商店')
    steam=data.get('steam') or {}
    if appid and str(match.get('appid'))==appid and steam.get('score') is not None:
        changes.update(steam=steam['score'],count=steam.get('total'),steamSource='Game Tier')
    box=data.get('heybox') or {}
    box_id=str(box.get('steamAppid') or box.get('appid') or '')
    if box.get('score') is not None and ((appid and appid==box_id) or
            (not box_id and normalized(box.get('name') or '') in names) or (not appid and normalized(box.get('name') or '') in names)):
        changes.update(box=box['score'],boxCount=box.get('ratingCount'),boxSource='Game Tier')
        if box_id.isdecimal():changes['boxAppid']=box_id
    if not appid:return changes,artwork
    if artwork is None and not game.get('cover'):
        asset=(item or {}).get('assets',{}).get('library_capsule')
        urls=[]
        if asset:urls.append('https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/'+appid+'/'+asset)
        urls.append('https://cdn.cloudflare.steamstatic.com/steam/apps/'+appid+'/library_600x900.jpg')
        for url in urls:
            try:
                artwork=thumb(io.BytesIO(read(url)))
                changes['coverSource']='Steam 游戏库'
                break
            except (ValueError,OSError):continue
    if 'box' not in changes:
        try:
            html=read('https://api.xiaoheihe.cn/game/get_game_detail_share/?steam_appid='+appid).decode()
            m=re.search(r'class="rate-score">\s*(\d+(?:\.\d+)?)\s*</div>\s*<div class="rate-sub">\s*([\d,]+)人评分',html)
            if m and 0<=float(m[1])<=10 and int(m[2].replace(',',''))>0:
                changes.update(box=float(m[1]),boxCount=int(m[2].replace(',','')),boxSource='小黑盒游戏页',boxAppid=appid)
        except (ValueError,OSError):pass
    return changes,artwork
