"""Measure allocated disk space below configured game roots without following reparse points."""
import ctypes
from ctypes import wintypes
import json
import os
import re
import stat
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
OUTPUT = PROJECT / "storage.json"
ARCHIVE = re.compile(r'\.(?:zip|zipx|7z|rar|tar|gz|gzip|bz2|xz|zst|tgz|tbz2?|txz|cab|iso|(?:7z|zip|rar)\.\d{3,}|r\d{2,}|z\d{2,})$', re.I)
VOLUME = re.compile(r'(?:\.part(\d+)\.(?:rar|exe)|\.(7z|zip|rar)\.(\d{3,})|\.([rz])(\d{2,}))$',re.I)
SFX_FIRST = re.compile(r'\.part0*1\.exe$',re.I)
RESOURCE = re.compile(r'(?:^|[\\._\s-])(?:assets?|streamingassets|resources?|redist|_commonredist|mods?|patch(?:es)?|updates?|soundtracks?|textures?|shaders?|locali[sz]ation|saves?|backups?|dlc|plugins?)(?:[\\._\s-]|$)|_Data\\|Content\\Paks\\|补丁|汉化包|修改器|存档|材质包|运行库', re.I)
RELEASE_SUFFIX = re.compile(r'(?:[\s._(（\[-]+(?:v(?:er(?:sion)?)?\.?\d|build[ ._-]*\d|repack\b|fitgirl\b|dodi\b|免安装|中文版|豪华版|完整版|insaneramzes\b)).*$',re.I)

def identity(name):
    return ''.join(c for c in RELEASE_SUFFIX.sub('',name).casefold() if c.isalnum())

def package_parts(path):
    """Return a display name, family and part order, preserving the parent directory."""
    m=VOLUME.search(path.name)
    if not m:
        return ARCHIVE.sub('',path.name),path.suffix.lower(),0
    if m[1]:
        return path.name[:m.start()],'.rar',int(m[1])
    if m[2]:
        return path.name[:m.start()],'.'+m[2].lower(),int(m[3])
    return path.name[:m.start()],'.rar' if m[4].lower()=='r' else '.zip',int(m[5])+1

def zip_has_game(path):
    try:
        with zipfile.ZipFile(path) as archive:
            return any(n.lower().endswith(('.exe','.msi','.iso','.chd','.cue','.xci','.nsp','.pkg','.rom','.nes','.sfc','.gba','.nds','.wbfs','.rvz','.gcm','.3ds','.jar','.appimage'))
                       for n in archive.namelist())
    except (OSError,zipfile.BadZipFile,NotImplementedError):
        return False

def uninstalled_packages(root, files, installed):
    groups={}
    for row in files:
        path=Path(row['name'])
        title,extension,part=package_parts(path)
        if RESOURCE.search(str(path)) or any(identity(label) in installed for label in (*path.parent.parts,title)):
            continue
        key=(path.parent,title.casefold(),extension)
        groups.setdefault(key,[]).append((part,row,title))
    packages=[]
    for (_,_,extension),parts in groups.items():
        parts.sort(key=lambda item:item[0])
        part,first,title=parts[0]
        if len(parts)==1 and SFX_FIRST.search(first['name']):
            continue
        if extension=='.zip' and len(parts)==1 and not part and not zip_has_game(Path(root)/first['name']):
            continue
        packages.append(dict(name=first['name'],title=title,bytes=sum(r['bytes'] for _,r,_ in parts),parts=len(parts)))
    return packages
kernel = ctypes.WinDLL("kernel32", use_last_error=True)

class StandardInfo(ctypes.Structure):
    _fields_ = [("allocated", ctypes.c_longlong), ("logical", ctypes.c_longlong),
                ("links", wintypes.DWORD), ("delete_pending", ctypes.c_byte),
                ("directory", ctypes.c_byte)]

def winfn(name, result, *args):
    fn = getattr(kernel, name)
    fn.restype = result
    fn.argtypes = args
    return fn

open_file = winfn("CreateFileW", wintypes.HANDLE, wintypes.LPCWSTR, wintypes.DWORD,
                  wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
standard_info = winfn("GetFileInformationByHandleEx", wintypes.BOOL, wintypes.HANDLE,
                      ctypes.c_int, wintypes.LPVOID, wintypes.DWORD)
close_file = winfn("CloseHandle", wintypes.BOOL, wintypes.HANDLE)

def allocated_bytes(path, hardlinks):
    # Metadata only. Share read/write/delete; do not lock games while measuring.
    handle = open_file("\\\\?\\" + path, 0x80, 7, None, 3, 0x00200000, None)
    if handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        info = StandardInfo()
        if not standard_info(handle, 1, ctypes.byref(info), ctypes.sizeof(info)):
            raise ctypes.WinError(ctypes.get_last_error())
        if info.links > 1:
            st = os.stat(path, follow_symlinks=False)
            key = (st.st_dev, st.st_ino)
            if key in hardlinks:
                return 0
            hardlinks.add(key)
        return max(0, info.allocated)
    finally:
        close_file(handle)

def is_link(entry):
    return bool(entry.stat(follow_symlinks=False).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)

def measure(entry, seen, root, archives):
    size = skipped = 0
    stack = [entry]
    while stack:
        item = stack.pop()
        try:
            if is_link(item):
                skipped += 1
            elif item.is_dir(follow_symlinks=False):
                with os.scandir(item.path) as children:
                    stack.extend(children)
            else:
                allocated = allocated_bytes(item.path, seen)
                size += allocated
                if archives is not None and (ARCHIVE.search(item.name) or SFX_FIRST.search(item.name)):
                    archives.append(dict(name=os.path.relpath(item.path, root), bytes=allocated))
        except OSError:
            skipped += 1
    return size, skipped

def scan(catalog=None):
    if catalog is None:
        catalog = json.loads((PROJECT / "snapshot.json").read_text(encoding="utf-8"))
    owners = {}
    installed=set()
    for game in catalog["games"]:
        installed.update(identity(n) for n in (game['title'],game.get('zh')) if n)
        for exe in map(Path, game["paths"]):
            for root in map(Path, catalog["roots"]):
                if exe.is_relative_to(root):
                    folder = root / exe.relative_to(root).parts[0]
                    owners.setdefault(str(folder).casefold(), set()).add(game["title"])
                    if folder!=exe:
                        installed.add(identity(folder.name))
    roots = []
    seen = set()
    for root in catalog["roots"]:
        group = dict(path=root, items=[], archives=[], skipped=0, available=True, basis="allocated")
        files=[]
        try:
            with os.scandir(root) as it:
                entries = sorted(it, key=lambda e: e.name.casefold())
            for entry in entries:
                names = sorted(owners.get(entry.path.casefold(), ()))
                size, skipped = measure(entry, seen, root, None if names else files)
                group["items"].append(dict(name=entry.name, bytes=size, titles=names, skipped=skipped))
                group["skipped"] += skipped
        except OSError:
            group["available"] = False
        group["archives"]=uninstalled_packages(root,files,installed)
        roots.append(group)
    return dict(measured=datetime.now(timezone.utc).isoformat(), archiveVersion=1, roots=roots)

def refresh():
    data = scan()
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=PROJECT, delete=False) as tmp:
        json.dump(data, tmp, ensure_ascii=False, indent=2)
    os.replace(tmp.name, OUTPUT)
    return data

if __name__ == "__main__":
    for r in refresh()["roots"]:
        print(r["path"], len(r["items"]), sum(i["bytes"] for i in r["items"]), "bytes,", r["skipped"], "skipped")
