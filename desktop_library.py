"""Persistent, filesystem-backed Windows game library used by the desktop bridge."""
import base64
import hashlib
import json
import os
import re
import stat
import subprocess
import tempfile
import threading
import time
from copy import deepcopy
from pathlib import Path

from scripts.storage import scan as measure_storage

SKIP_DIRS = {'engine', 'plugins', 'redist', 'redists', '_commonredist', 'support',
             'tools', 'tool', 'thirdparty', 'savedata', 'savedata_backups', 'vaultcache',
             'steam_settings', 'installerresources', 'installers', '$recycle.bin',
             'system volume information', 'node_modules', '.git'}
JUNK = re.compile(r'unins|uninstall|setup|installer|redist|crash|helper|trainer|\.part\d+|'
                  r'reporter|prereq|updater|dotnet|vc_redist|修改器|卸载|zadig|dxdiag', re.I)
GENERIC = {'game.exe','launcher.exe','开始游戏.exe','启动游戏.exe','play.exe'}
COVER_LOOKUP_VERSION = 3
SCAN_INTERVAL = 6 * 60 * 60


def normalized(name):
    return ''.join(c for c in name.casefold() if c.isalnum())


def entry_id(title, path):
    return hashlib.sha256((title+'\0'+str(path).casefold()).encode()).hexdigest()[:24]


def atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile('w', encoding='utf8', dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            json.dump(data, f, ensure_ascii=False)
        except Exception:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def under(path, roots):
    return any(path.is_relative_to(Path(root)) for root in roots)


def exe_files(root, visit=None):
    stack = [root]
    while stack:
        folder = stack.pop()
        try:
            with os.scandir(folder) as entries:
                if visit is not None:
                    visit(folder)
                for item in entries:
                    if item.stat(follow_symlinks=False).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                        continue
                    name = item.name.casefold()
                    if item.is_dir(follow_symlinks=False):
                        if name not in SKIP_DIRS and not JUNK.search(name):
                            stack.append(Path(item.path))
                    elif name.endswith('.exe') and not JUNK.search(name):
                        yield Path(item.path)
        except OSError:
            if folder == root:
                raise
            continue


class Library:
    def __init__(self, catalog, data_dir):
        self.seed = catalog
        self.home = Path(data_dir)
        self.lock = threading.RLock()
        # Serialize changes to roots and launcher mappings, not reads or gameplay.
        self._scan_lock = threading.RLock()
        self.file = self.home/'library.json'
        self.by_exe = {}
        self.folder_titles = {}
        self.meta = {g['title']: {k:v for k,v in g.items() if k != 'paths'} for g in catalog['games']}
        for game in catalog['games']:
            for value in game['paths']:
                path = Path(value)
                self.by_exe.setdefault(path.name.casefold(), set()).add(game['title'])
                for root in map(Path, catalog['roots']):
                    if path.is_relative_to(root):
                        self.folder_titles[path.relative_to(root).parts[0].casefold()] = game['title']
        self.state = dict(games=[], defaults={}, manual={}, custom={}, favorites=[], disabled=[], overrides={})
        if self.file.exists():
            saved = json.loads(self.file.read_text(encoding='utf8'))
            self.state.update(saved)
        if 'roots' not in self.state:
            self.state['roots'] = [r for r in catalog['roots'] if Path(r).is_dir()]
        self.usage = dict(roots=[], measured='')
        if (self.home/'storage.json').exists():
            self.usage = json.loads((self.home/'storage.json').read_text(encoding='utf8'))

    def _save(self):
        atomic_json(self.file, self.state)

    def _due_roots(self):
        last = self.state.get('lastScanAt')
        roots = self.state['roots']
        if not isinstance(last, (int, float)) or not 0 <= time.time() - last < SCAN_INTERVAL:
            return roots
        return [r for r in roots if r in self.state.get('offline', [])]

    def scan(self, on_progress=None, *, automatic=False):
        with self._scan_lock:
            with self.lock:
                all_roots = list(self.state['roots'])
                roots = self._due_roots() if automatic else all_roots
                if automatic and not roots:
                    return self.view()
                manual = deepcopy(self.state['manual'])
                previous = [(g['title'], g['paths'], g.get('candidate')) for g in self.state['games']]
            groups = {}
            uncertain = set()
            offline = []
            folders = executables = 0
            index = 0
            root = None
            last_report = 0.

            def report(phase, path=None, force=False):
                nonlocal last_report
                now = time.monotonic()
                if on_progress is None or (not force and now-last_report < .15):
                    return
                last_report = now
                on_progress(dict(phase=phase, root=str(root) if root else '', index=index,
                                 total=len(roots), path=str(path) if path else '',
                                 folders=folders, executables=executables, games=len(groups)))

            def visit(folder):
                nonlocal folders
                folders += 1
                report('walking', folder)

            manual_titles={str(Path(p)).casefold():title for title,paths in manual.items() for p in paths}
            for index, value in enumerate(roots, start=1):
                root = Path(value)
                report('walking', root, force=True)
                installs = {}
                try:
                    for exe in exe_files(root, visit if on_progress is not None else None):
                        executables += 1
                        rel = exe.relative_to(root)
                        folder = root if len(rel.parts)==1 else root/rel.parts[0]
                        installs.setdefault(folder, []).append(exe)
                except OSError:
                    offline.append(value)
                    continue
                report('matching', root, force=True)
                for folder, files in installs.items():
                    report('matching', folder)
                    folder_title = self.folder_titles.get(folder.name.casefold())
                    matched = False
                    for exe in files:
                        choices = self.by_exe.get(exe.name.casefold(), set())
                        title = manual_titles.get(str(exe).casefold()) or (folder_title if folder_title in choices else None)
                        if not title and len(choices)==1 and exe.name.casefold() not in GENERIC:
                            title = next(iter(choices))
                        if title:
                            groups.setdefault(title, set()).add(str(exe))
                            matched = True
                    if matched:
                        continue
                    # Unknown titles are explicitly presented for launcher selection on first use.
                    plausible = [exe for exe in files if normalized(exe.stem)==normalized(folder.name)
                                 or exe.name.casefold() in GENERIC or '启动' in exe.name]
                    if not plausible:
                        plausible = [exe for exe in files if exe.parent==folder or
                                     exe.name.casefold().endswith('-win64-shipping.exe')]
                    if plausible:
                        title = folder_title or folder.name
                        uncertain.add(title)
                        groups.setdefault(title, set()).update(map(str, plausible))
            # A retry for an offline drive must not walk the other drives again.
            scanned = set(roots) - set(offline)
            retained = set(all_roots) - scanned
            for title, paths, candidate in previous:
                for p in paths:
                    if under(Path(p), retained):
                        groups.setdefault(title, set()).add(p)
                        if candidate: uncertain.add(title)
            for title, paths in manual.items():
                for p in paths:
                    if under(Path(p),scanned) and Path(p).is_file():
                        groups.setdefault(title,set()).add(p)
            report('finishing', force=True)
            return self._publish_scan(groups, uncertain, offline, roots == all_roots)

    def _publish_scan(self, groups, uncertain, offline, full_scan):
        # Merge with the latest launches, preferences and metadata, then publish atomically.
        with self.lock:
            for title, path in self.state['defaults'].items():
                if title not in groups and under(Path(path), self.state['roots']):
                    groups[title] = {path}
            items=[]
            for title,paths in groups.items():
                g = dict(self.meta.get(title, dict(title=title, zh=title, genre='本地游戏')))
                g.update(self.state['overrides'].get(title,{}))
                g.update(paths=sorted(paths,key=str.casefold),candidate=title in uncertain)
                items.append(g)
            rank={title:i for i,title in enumerate(self.meta)}
            items.sort(key=lambda g:(rank.get(g['title'],len(rank)),g['title'].casefold()))
            changes = dict(games=items, offline=offline)
            if full_scan:
                changes['lastScanAt'] = time.time()
            atomic_json(self.file, {**self.state, **changes})
            self.state.update(changes)
            return self.view()

    def view(self):
        with self.lock:
            result={k:deepcopy(self.state.get(k,[])) for k in ('roots','games','favorites','disabled','offline')}
            result['scanDue'] = bool(self._due_roots())
            result['lastScanAt'] = self.state.get('lastScanAt')
            result['images']={}
            for g in result['games']:
                t=g['title']
                g['lastOpened']=self.state.get('lastOpened',{}).get(t,0)
                g['entries']=[dict(id=entry_id(t,p),path=p,preferred=p==self.state['defaults'].get(t)) for p in g['paths']]
                for source,custom in [('自选封面',self.state['custom'].get(t)),(g.get('coverSource') or 'Steam 游戏库',self.state.get('downloaded',{}).get(t))]:
                    if not custom or not (self.home/'covers'/custom).is_file():continue
                    key='custom-'+custom
                    result['images'][key]='data:image/webp;base64,'+base64.b64encode((self.home/'covers'/custom).read_bytes()).decode()
                    g.update(cover=key,coverSource=source)
                    break
                g['needsLookup']=not g.get('cover') and (
                    self.state.get('coverLookupVersion',{}).get(t)!=COVER_LOOKUP_VERSION or
                    time.time()-self.state.get('checked',{}).get(t,0)>86400)
            result['storage']=self.usage
            return result

    def add_root(self, path, on_progress=None):
        with self._scan_lock:
            root=Path(path).resolve(strict=True)
            if not root.is_dir(): raise ValueError('请选择游戏目录。')
            for old in map(Path,self.state['roots']):
                if old==root: return self.scan(on_progress)
                if root.is_relative_to(old) or old.is_relative_to(root): raise ValueError('该目录与现有扫描目录重叠。')
            with self.lock:
                self.state['roots'].append(str(root))
                self.state.pop('lastScanAt', None)
            return self.scan(on_progress)

    def remove_root(self, root, on_progress=None):
        with self._scan_lock:
            with self.lock:
                if root in self.state['roots']: self.state['roots'].remove(root)
                if root in self.state['disabled']: self.state['disabled'].remove(root)
                self.state.pop('lastScanAt', None)
                self.usage['roots']=[r for r in self.usage['roots'] if r['path']!=root]
                atomic_json(self.home/'storage.json',self.usage)
            return self.scan(on_progress)

    def setting(self, key, value, on):
        with self.lock:
            allowed=self.state['roots'] if key=='disabled' else [g['title'] for g in self.state['games']]
            if key not in ('disabled','favorites') or value not in allowed: raise ValueError('条目已变更。')
            values=self.state[key]
            if on and value not in values: values.append(value)
            elif not on and value in values: values.remove(value)
            self._save()

    def _game(self,title):
        for g in self.state['games']:
            if g['title']==title: return g
        raise ValueError('游戏不在当前目录中，请重新扫描。')

    def launch(self,title,selected=None):
        with self.lock:
            game=self._game(title)
            roots=[r for r in self.state['roots'] if r not in self.state['disabled']]
            paths=[p for p in game['paths'] if under(Path(p),roots)]
            if selected:
                path=next((p for p in paths if entry_id(title,p)==selected),None)
                if not path: raise ValueError('此入口已不在当前游戏库。')
            else:
                path=self.state['defaults'].get(title)
                if path not in paths:
                    if path and under(Path(path),roots) and not Path(path).is_file():
                        return {'missing':True}
                    if len(paths)!=1 or game.get('candidate'): return {'choose':True}
                    path=paths[0]
            exe=Path(path)
            if exe.suffix.lower()!='.exe' or not exe.is_file() or not under(exe.resolve(),roots):
                return {'missing':True}
            try:
                subprocess.Popen([str(exe)],cwd=str(exe.parent),shell=False,close_fds=True)
            except OSError as error:
                raise ValueError(f'Windows 未能启动此入口（{error.winerror}）：{error.strerror}') from error
            self.state['defaults'][title]=str(exe)
            opened=time.time_ns()//1_000_000
            self.state.setdefault('lastOpened',{})[title]=opened
            self._save()
            return {'started':True,'lastOpened':opened,'entry':entry_id(title,exe)}

    def relink(self,title,path):
        with self._scan_lock:
            exe=Path(path).resolve(strict=True)
            if exe.suffix.lower()!='.exe' or not exe.is_file() or not under(exe,self.state['roots']):
                raise ValueError('请选择已添加的游戏目录中的 EXE。')
            with self.lock:
                self._game(title)
                manual=self.state['manual'].setdefault(title,[])
                if str(exe) not in manual: manual.append(str(exe))
                self.state['defaults'][title]=str(exe)
                self.state.pop('lastScanAt', None)
            return self.scan()

    def measure(self):
        # A first scan may still be identifying installations. Wait without
        # holding the library lock, so the analysis gets the right owners.
        with self._scan_lock, self.lock:
            roots = list(self.state['roots'])
            games = deepcopy(self.state['games'])
        usage = measure_storage({'roots':roots,'games':games})
        with self.lock:
            if roots != self.state['roots']:
                raise ValueError('游戏目录已变更，请重新分析。')
            atomic_json(self.home/'storage.json',usage)
            self.usage = usage
            return usage

    def reveal_storage(self, root, name):
        with self.lock:
            if root not in self.state['roots'] or root in self.state['disabled']:
                raise ValueError('该目录已移出或停用，请重新分析。')
            group=next((g for g in self.usage['roots'] if g['path']==root),None)
            if not group or not any(row['name']==name for key in ('items','archives') for row in group.get(key,[])):
                raise ValueError('此项目已不在扫描结果中，请重新分析。')
            base=Path(root)
            target=base/name
            try:
                resolved=target.resolve(strict=True)
                if resolved==base or not resolved.is_relative_to(base.resolve(strict=True)) or resolved!=target:
                    raise ValueError('该位置已变更，请重新分析。')
                if resolved.is_dir():
                    os.startfile(str(resolved),'explore')
                else:
                    explorer=Path(os.environ['SystemRoot'])/'explorer.exe'
                    subprocess.Popen(f'"{explorer}" /select,"{resolved}"',executable=str(explorer),shell=False)
            except OSError as error:
                raise ValueError('无法打开此位置。请检查磁盘连接，或重新分析更新列表。') from error
