"""Exercise the shipping EXE via Windows UI Automation; only harmless fixture games are launched."""
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path
from shutil import copyfile
from pywinauto import Application
from pywinauto.timings import wait_until

ROOT=Path(__file__).resolve().parents[1]
EXE=Path(os.environ.get('GAMEFOLIO_TEST_EXE', ROOT/'release'/'Gamefolio'/'Gamefolio.exe'))

def eventually(predicate, timeout=30):
    wait_until(timeout,0.2,predicate)

def main():
    with tempfile.TemporaryDirectory(prefix='GamefolioUI-',ignore_cleanup_errors=True) as work:
        base=Path(work)
        root=base/'测试 游戏库'
        home=base/'profile'
        home.mkdir()
        folders=[root/'发行版 A',root/'发行版 B',root/'Cocoon']
        for folder in folders: folder.mkdir(parents=True)
        stub=base/'fixture.cs'
        stub.write_text('using System;using System.IO;class Game{static void Main(){File.AppendAllText("launched.txt",Directory.GetCurrentDirectory()+"\\n");}}')
        csc=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
        exe=folders[0]/'Brotato.exe'
        subprocess.run([str(csc),'/nologo','/target:winexe','/out:'+str(exe),str(stub)],check=True)
        copyfile(exe,folders[1]/'Brotato.exe')
        copyfile(exe,folders[2]/'universe.exe')
        copyfile(exe,folders[2]/'setup.exe')
        (home/'library.json').write_text(json.dumps(dict(roots=[str(root)])),encoding='utf8')
        env=dict(os.environ,GAMEFOLIO_DATA_DIR=str(home),WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS='--force-renderer-accessibility --remote-debugging-port=0')
        # Exercise the shipping runtime without a system Python or virtual environment on PATH.
        win_dir=Path(os.environ['SystemRoot'])
        env['PATH']=os.pathsep.join(map(str,(win_dir/'System32',win_dir)))
        for key in ('PYTHONHOME','PYTHONPATH','VIRTUAL_ENV'):
            env.pop(key,None)
        process=subprocess.Popen([str(EXE)],env=env,cwd=base)
        win=None
        try:
            app=Application(backend='uia').connect(process=process.pid,timeout=20)
            win=app.window(title='游匣 Gamefolio',control_type='Window',class_name_re='WindowsForms10[.]Window.*',visible_only=True,found_index=0)
            win.wait('visible',timeout=30)
            def button(label):
                return win.child_window(title=label,control_type='Button',found_index=0)
            def click(label):
                def enabled_button():
                    return next((b for b in win.descendants(title=label,control_type='Button')
                                 if b.is_enabled()),None)
                wait_until(18,0.2,enabled_button,op=lambda ctrl,_:ctrl is not None).invoke()
            def pick_path(path):
                dialog=win.child_window(class_name='#32770',control_type='Window',found_index=0)
                dialog.wait('visible',timeout=12)
                edits=dialog.descendants(control_type='Edit')
                entry=next(e for e in edits if e.element_info.automation_id in ('1148','1152','1001')
                           or e.parent().element_info.automation_id=='1148')
                entry.set_focus()
                entry.set_edit_text(str(path))
                entry.type_keys('{ENTER}',set_foreground=False)
                if path.is_dir() and dialog.exists(timeout=1):
                    options=dialog.descendants(control_type='Button')
                    confirm=next(b for b in options if b.window_text().startswith(('选择文件夹','Select Folder')))
                    confirm.invoke()
                dialog.wait_not('visible',timeout=10)
            click('启动 茧')
            eventually(lambda:(folders[2]/'launched.txt').exists() and
                       Path((folders[2]/'launched.txt').read_text(encoding='utf8').strip())==folders[2])
            print('PASS single cover launches intended executable with correct working directory',flush=True)
            click('启动 土豆兄弟')
            eventually(lambda:len(win.descendants(title='启动',control_type='Button'))==2)
            win.descendants(title='启动',control_type='Button')[1].invoke()
            eventually(lambda:(folders[1]/'launched.txt').exists())
            click('启动 土豆兄弟')
            eventually(lambda:len((folders[1]/'launched.txt').read_text(encoding='utf8').splitlines())==2)
            assert not (folders[0]/'launched.txt').exists()
            print('PASS multi-install choice then single-click default',flush=True)
            recent=win.child_window(title='最近打开',control_type='RadioButton',found_index=0)
            def density_slider():
                return win.child_window(title='每行游戏数量',control_type='Slider',found_index=0).wrapper_object()
            subprocess.run(['node',str(ROOT/'tests'/'set_gallery_density.mjs'),str(home)],check=True,timeout=15)
            eventually(lambda:density_slider().iface_range_value.CurrentValue==2)
            recent.wrapper_object().select()
            def first_cover():
                names=(b.window_text() for b in win.descendants(control_type='Button'))
                return next((name for name in names if name.startswith('启动 ')), '')
            eventually(lambda:first_cover()=='启动 土豆兄弟')
            switch='切换到深色模式' if button('切换到深色模式').exists() else '切换到浅色模式'
            opposite='切换到浅色模式' if switch=='切换到深色模式' else '切换到深色模式'
            click(switch)
            eventually(lambda:button(opposite).exists())
            click('土豆兄弟 · 详情')
            eventually(lambda:any('小黑盒' in el.window_text() for el in win.descendants(control_type='Text')))
            click('关闭')
            click('空间分析')
            click('重新分析')
            eventually(lambda:(home/'storage.json').is_file())
            entries=json.loads((home/'storage.json').read_text(encoding='utf8'))['roots'][0]['items']
            assert len(entries)==3 and all(v['bytes']>0 for v in entries)
            click('封面收藏馆')
            click('目录管理')
            click('重新扫描')
            eventually(lambda:button('重新扫描').is_enabled())
            click('关闭')
            (folders[2]/'universe.exe').unlink()
            click('启动 茧')
            eventually(lambda:button('重新定位 EXE').exists())
            print('PASS details, storage, rescan, missing-file repair path',flush=True)
            replacement=folders[2]/'Replacement.exe'
            copyfile(exe,replacement)
            click('重新定位 EXE')
            pick_path(replacement)
            eventually(lambda:'Replacement.exe' in (home/'library.json').read_text(encoding='utf8'))
            click('关闭')
            click('启动 茧')
            eventually(lambda:len((folders[2]/'launched.txt').read_text(encoding='utf8').splitlines())==2)
            more=base/'新增目录'
            more.mkdir()
            copyfile(exe,more/'Thronefall.exe')
            click('目录管理')
            click('添加目录')
            pick_path(more)
            eventually(lambda:str(more) in json.loads((home/'library.json').read_text(encoding='utf8'))['roots'])
            click('关闭')
            eventually(lambda:button('启动 王权陨落').exists())
            print('PASS native EXE picker, repaired launch, native directory picker and library import',flush=True)
            win.close()
            process.wait(10)
            def scan_time():
                return json.loads((home/'library.json').read_text(encoding='utf8'))['lastScanAt']
            last_scan=scan_time()
            added=more/'Dunjungle'
            added.mkdir()
            copyfile(exe,added/'Dunjungle.exe')
            process=subprocess.Popen([str(EXE)],env=env,cwd=base)
            app=Application(backend='uia').connect(process=process.pid,timeout=20)
            win=app.window(title='游匣 Gamefolio',control_type='Window',class_name_re='WindowsForms10[.]Window.*',visible_only=True,found_index=0)
            win.wait('visible',timeout=30)
            eventually(lambda:first_cover()=='启动 茧' and button(opposite).exists())
            assert density_slider().iface_range_value.CurrentValue==2
            click('启动 土豆兄弟')
            eventually(lambda:len((folders[1]/'launched.txt').read_text(encoding='utf8').splitlines())==3)
            eventually(lambda:first_cover()=='启动 土豆兄弟')
            print('PASS recent order reacts to launches, theme and sort survive restart',flush=True)
            print('PASS saved launcher survives full process restart',flush=True)
            assert scan_time()==last_scan and not button('启动 丛林地牢').exists(timeout=1)
            click('目录管理')
            click('重新扫描')
            eventually(lambda:scan_time()>last_scan and button('重新扫描').is_enabled())
            click('关闭')
            eventually(lambda:button('启动 丛林地牢').exists())
            print('PASS warm restart skips scan and manual refresh discovers new game',flush=True)
        except Exception:
            for marker in root.rglob('launched.txt'):
                print('Fixture working directory:',repr(marker.read_text(encoding='utf8')), 'expected:',repr(str(marker.parent)),flush=True)
            if win and win.exists(timeout=1):
                print('Active child windows:',[x.window_text() for x in win.children(control_type='Window')],flush=True)
            print('State persisted:',(home/'library.json').read_text(encoding='utf8')[:400],flush=True)
            raise
        finally:
            if process.poll() is None:
                for dlg in win.children(class_name='#32770'):
                    dlg.close()
            if win and win.exists(timeout=1):win.close()
            try:process.wait(8)
            except subprocess.TimeoutExpired:process.terminate();process.wait(5)

if __name__=='__main__':
    main()
