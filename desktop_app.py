"""Native Windows entry point. The bridge belongs only to the packaged local document."""
import ctypes
import hashlib
import json
import os
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import url2pathname

import webview
from PIL import Image, ImageOps
from desktop_library import COVER_LOOKUP_VERSION, Library

ROOT = Path(__file__).resolve().parent
HOME = Path(os.environ.get('GAMEFOLIO_DATA_DIR',Path(os.environ['LOCALAPPDATA'])/'Gamefolio'))
PAGE = ROOT/'desktop.html'
if not PAGE.exists():
    PAGE = ROOT/'build'/'desktop-ui'/'desktop.html'
TITLE = '游匣 Gamefolio'


class DesktopAPI:
    def __init__(self, library):
        self._library = library
        self._window = None
        self._scan_lock = threading.Lock()
        self._scan_progress = None

    def _check(self):
        url = urlsplit(self._window.get_current_url() or '')
        if url.scheme!='file' or url.netloc or Path(url2pathname(url.path)).resolve()!=PAGE.resolve():
            raise ValueError('请从游匣主窗口使用此功能。')
        return self._library

    def _scan(self, action, *args, **kwargs):
        with self._scan_lock:
            try:
                return action(*args, **kwargs, on_progress=lambda state: setattr(self, '_scan_progress', state))
            finally:
                self._scan_progress = None

    def scan_progress(self):
        self._check()
        return self._scan_progress

    def load_library(self):
        return self._check().view()

    def scan_library(self, automatic=False):
        return self._scan(self._check().scan, automatic=automatic)

    def add_directory(self):
        lib=self._check()
        selection=self._window.create_file_dialog(webview.FileDialog.FOLDER)
        return self._scan(lib.add_root, selection[0]) if selection else None

    def forget_directory(self, root):
        return self._scan(self._check().remove_root, root)

    def preference(self,key,value,on):
        self._check().setting(key,value,bool(on))
        return True

    def run_game(self,title,selected=None):
        return self._check().launch(title,selected)

    def select_launcher(self,title):
        lib=self._check()
        selection=self._window.create_file_dialog(webview.FileDialog.OPEN,file_types=('游戏程序 (*.exe)',))
        return lib.relink(title,selection[0]) if selection else None

    def analyze_space(self):
        return self._check().measure()

    def reveal_storage(self,root,name):
        self._check().reveal_storage(root,name)
        return True

    def choose_cover(self,title):
        lib=self._check()
        selected=self._window.create_file_dialog(webview.FileDialog.OPEN,file_types=('图片 (*.png;*.jpg;*.jpeg;*.webp)',))
        if not selected: return None
        with lib.lock:
            lib._game(title)
            name=hashlib.sha256(title.encode()).hexdigest()[:24]+'.webp'
            folder=lib.home/'covers'
            folder.mkdir(parents=True,exist_ok=True)
            with Image.open(selected[0]) as src:
                im=ImageOps.exif_transpose(src).convert('RGB')
                im.thumbnail((600,900))
                tmp=folder/(name+'.tmp')
                im.save(tmp,format='WEBP',quality=87)
                os.replace(tmp,folder/name)
            lib.state['custom'][title]=name
            lib._save()
            return lib.view()

    def refresh_metadata(self,title):
        from desktop_metadata import lookup
        lib=self._check()
        with lib.lock:
            game=lib._game(title).copy()
            roots=list(lib.state['roots'])
        details, artwork=lookup(game,roots)
        with lib.lock:
            game=lib._game(title)
            game.update(details)
            lib.state.setdefault('checked',{})[title]=time.time()
            lib.state.setdefault('coverLookupVersion',{})[title]=COVER_LOOKUP_VERSION
            lib.state['overrides'].setdefault(title,{}).update(details)
            if artwork is not None:
                name=hashlib.sha256(('steam:'+title).encode()).hexdigest()[:24]+'.webp'
                folder=lib.home/'covers'
                folder.mkdir(parents=True,exist_ok=True)
                tmp=folder/(name+'.tmp')
                tmp.write_bytes(artwork)
                os.replace(tmp,folder/name)
                cached=lib.state.setdefault('downloaded',{})
                cached[title]=name
            lib._save()
            return {'library':lib.view(),'updated':bool(details or artwork)}


def main():
    HOME.mkdir(parents=True,exist_ok=True)
    # A separate profile has its own lock (including QA profiles).
    lock_name='Local\\Gamefolio-'+hashlib.sha256(str(HOME.resolve()).casefold().encode()).hexdigest()[:24]
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.CreateMutexW.restype=ctypes.c_void_p
    handle=kernel.CreateMutexW(None,False,lock_name)
    if handle and ctypes.get_last_error()==183:
        hwnd=ctypes.windll.user32.FindWindowW(None,TITLE)
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd,9)
            ctypes.windll.user32.SetForegroundWindow(hwnd)
        return
    try:
        catalog=ROOT/'snapshot.json'
        if not catalog.exists():
            catalog=ROOT/'catalog.json'
        seed=json.loads(catalog.read_text(encoding='utf8'))
        api=DesktopAPI(Library(seed,HOME))
        api._window=webview.create_window(TITLE,url=PAGE.as_uri(),js_api=api,width=1260,height=850,
                         min_size=(760,540),background_color='#faf7f0',text_select=True)
        webview.start(gui='edgechromium',private_mode=False,storage_path=str(HOME/'WebView2'),
                      icon=str(PAGE.parent/'gamefolio.ico'))
    except Exception as exc:
        message=str(exc)
        if 'Python.Runtime.Loader.Initialize' in message:
            message+='\n\n游匣自带的 .NET 组件加载失败。请运行游匣 Windows 安装程序以修复程序文件。'
        elif 'webview2' in message.casefold():
            message+='\n\n请运行游匣 Windows 安装程序检查 WebView2 Runtime。'
        ctypes.windll.user32.MessageBoxW(0,message,TITLE,16)
    finally:
        if handle: kernel.CloseHandle(ctypes.c_void_p(handle))


if __name__=='__main__':
    main()
