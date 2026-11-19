"""Look up a desktop library entry using the existing Game Tier API and public store pages."""
import io
import json
import re
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
from PIL import Image
from desktop_library import normalized

def read(url, maximum=6_000_000):
    with urlopen(Request(url,headers={'User-Agent':'Gamefolio/1.0'}),timeout=9) as r:
        data=r.read(maximum+1)
    if len(data)>maximum: raise ValueError('响应过大')
    return data

def request_json(url):
    try:
        return json.loads(read(url))
    except (ValueError,OSError,URLError):
        return {}

def lookup(game):
    title=game['title']
    names={normalized(n) for n in (game.get('zh'),title) if n}
    data=request_json('https://game-rating-lookup-api.holynova.workers.dev/api/ratings?q='+quote(title))
    changes={}
    appid=str(game.get('appid') or '')
    match=data.get('matched') or {}
    confirmed=normalized(match.get('name','')) in names or (appid and str(match.get('appid'))==appid)
    if confirmed and str(match.get('appid','')).isdigit() and (not appid or str(match['appid'])==appid):
        appid=str(match['appid'])
        steam=data.get('steam') or {}
        if steam.get('score') is not None:
            changes.update(steam=steam['score'],count=steam.get('total'),steamSource='Game Tier')
    box=data.get('heybox') or {}
    if box.get('score') is not None and (normalized(box.get('name') or '') in names or
            (appid and str(box.get('steamAppid') or box.get('appid'))==appid)):
        changes.update(box=box['score'],boxCount=box.get('ratingCount'),boxSource='Game Tier')
        box_id=str(box.get('steamAppid') or box.get('appid') or '')
        if re.fullmatch(r'[1-9][0-9]*',box_id):
            changes['boxAppid']=box_id
    if not appid:
        items=request_json('https://store.steampowered.com/api/storesearch/?cc=us&l=english&term='+quote(title)).get('items',[])
        exact={str(i['id']) for i in items if normalized(i.get('name','')) in names}
        if len(exact)==1: appid=exact.pop()
    if not appid.isdigit(): return changes,None
    query=dict(ids=[dict(appid=int(appid))],context=dict(language='english',country_code='US'),
               data_request=dict(include_assets=True,include_reviews=True))
    items=request_json('https://api.steampowered.com/IStoreBrowseService/GetItems/v1/?input_json='+
                       quote(json.dumps(query,separators=(',',':')))).get('response',{}).get('store_items',[])
    artwork=None
    for item in items:
        if str(item.get('appid'))!=appid or item.get('type')!=0: continue
        if not game.get('appid') and normalized(item.get('name','')) not in names: continue
        if appid!=game.get('appid'): changes['appid']=appid
        summary=item.get('reviews',{}).get('summary_filtered') or {}
        if 'steam' not in changes and summary.get('review_count'):
            changes.update(steam=summary['percent_positive'],count=summary['review_count'],steamSource='Steam 商店')
        asset=(item.get('assets') or {}).get('library_capsule')
        if asset and not game.get('cover'):
            try:
                im=Image.open(io.BytesIO(read('https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/'+appid+'/'+asset))).convert('RGB')
                im.thumbnail((540,810)); dest=io.BytesIO(); im.save(dest,'WEBP',quality=86); artwork=dest.getvalue()
            except (ValueError,OSError): pass
    if 'box' not in changes:
        try:
            html=read('https://api.xiaoheihe.cn/game/get_game_detail_share/?steam_appid='+appid).decode()
            match=re.search(r'class="rate-score">\s*(\d+(?:\.\d+)?)\s*</div>\s*<div class="rate-sub">\s*([\d,]+)人评分', html)
            if match and 0<=float(match[1])<=10 and int(match[2].replace(',',''))>0:
                changes.update(box=float(match[1]),boxCount=int(match[2].replace(',','')),boxSource='小黑盒游戏页',boxAppid=appid)
        except (ValueError,OSError): pass
    return changes,artwork
