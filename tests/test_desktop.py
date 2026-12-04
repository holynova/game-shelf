"""Windows desktop regression tests; run with unittest discover -s tests."""
import json
import shutil
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from desktop_library import COVER_LOOKUP_VERSION, Library, entry_id

class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)/'Games'
        self.root.mkdir()
        self.seed={'roots':[str(self.root)],'games':[{'title':'Puzzle','zh':'拼图',
            'paths':[str(self.root/'Puzzle'/'Puzzle.exe')]}]}
        self.home=Path(self.temp.name)/'profile'
        self.lib=Library(self.seed,self.home)

    def file(self,name,content=b'test'):
        path=self.root/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(content)
        return path

    def test_scan_relocation_and_persistence(self):
        path=self.file('Puzzle/Puzzle.exe')
        self.file('Puzzle/UnityCrashHandler64.exe')
        self.file('OnlyInstaller/unins000.exe')
        data=self.lib.scan()
        self.assertEqual(data['games'][0]['paths'],[str(path)])
        self.assertEqual(len(data['games']),1)
        self.lib.setting('favorites','Puzzle',True)
        self.assertEqual(data['games'][0]['lastOpened'],0)
        with patch('desktop_library.subprocess.Popen') as launch:
            result=self.lib.launch('Puzzle')
            self.assertTrue(result['started'])
            self.assertGreater(result['lastOpened'],0)
            self.assertEqual(launch.call_args.kwargs['cwd'],str(path.parent))
        path.unlink()
        self.assertTrue(self.lib.launch('Puzzle')['missing'])
        new=self.file('Puzzle/Alternative.exe')
        self.lib.relink('Puzzle',new)
        restored=Library(self.seed,self.home)
        self.assertEqual(restored.state['defaults']['Puzzle'],str(new))
        self.assertEqual(restored.state['favorites'],['Puzzle'])
        self.assertEqual(restored.scan()['games'][0]['lastOpened'],result['lastOpened'])

    def test_entry_choice_and_boundaries(self):
        self.file('First/Puzzle.exe')
        second=self.file('Second/Puzzle.exe')
        self.lib.scan()
        self.assertTrue(self.lib.launch('Puzzle')['choose'])
        with patch('desktop_library.subprocess.Popen') as launch:
            self.lib.launch('Puzzle',entry_id('Puzzle',second))
            self.lib.launch('Puzzle')
            self.assertEqual(launch.call_args.args[0],[str(second)])
            with self.assertRaises(ValueError):
                self.lib.launch('Puzzle','unknown-id')
            self.lib.setting('disabled',str(self.root),True)
            self.assertTrue(self.lib.launch('Puzzle')['choose'])
        outside=Path(self.temp.name)/'other.exe'
        outside.touch()
        with self.assertRaises(ValueError):
            self.lib.relink('Puzzle',outside)

    def test_cover_retry_after_upgrade_and_custom_priority(self):
        self.file('Puzzle/Puzzle.exe')
        self.lib.scan()
        state=self.lib.state
        state['checked']={'Puzzle':time.time()}
        state['downloaded']={'Puzzle':'automatic.webp'}
        self.assertTrue(self.lib.view()['games'][0]['needsLookup'])
        state['coverLookupVersion']={'Puzzle':COVER_LOOKUP_VERSION}
        self.assertFalse(self.lib.view()['games'][0]['needsLookup'])
        covers=self.home/'covers'
        covers.mkdir()
        (covers/'automatic.webp').write_bytes(b'automatic')
        state['custom']['Puzzle']='chosen.webp'
        self.assertEqual(self.lib.view()['games'][0]['cover'],'custom-automatic.webp')
        (covers/'chosen.webp').write_bytes(b'chosen')
        self.assertEqual(self.lib.view()['games'][0]['coverSource'],'自选封面')

    def test_custom_root_and_storage(self):
        other=Path(self.temp.name)/'Other'
        folder=other/'New Title'
        folder.mkdir(parents=True)
        (folder/'New Title.exe').write_bytes(b'sample'*8192)
        self.lib.add_root(other)
        self.assertTrue(self.lib.view()['games'][0]['candidate'])
        measured=self.lib.measure()
        self.assertGreater(measured['roots'][1]['items'][0]['bytes'],0)
        with self.assertRaises(ValueError):
            self.lib.add_root(folder)
        self.lib.remove_root(str(other))
        self.assertFalse(self.lib.view()['games'])
        self.assertTrue((folder/'New Title.exe').exists())

    def test_scan_reports_real_counts_and_phases(self):
        self.file('Puzzle/Puzzle.exe')
        self.file('Puzzle/setup.exe')
        self.file('Puzzle/levels/level.data')
        roots=self.lib.state['roots']
        roots.append(str(Path(self.temp.name)/'Offline'))
        progress=[]
        result=self.lib.scan(progress.append)
        first=progress[0]
        self.assertEqual((first['phase'],first['index'],first['total'],first['root']),
                         ('walking',1,2,str(self.root)))
        self.assertTrue(any(p['phase']=='matching' and p['executables']==1 for p in progress))
        self.assertEqual((progress[-1]['phase'],progress[-1]['folders'],progress[-1]['games']),
                         ('finishing',3,1))
        self.assertEqual(result['offline'],[roots[-1]])

    def test_uninstalled_packages_and_explorer(self):
        installed=self.file('Puzzle/Puzzle.exe')
        self.file('Puzzle/downloads/AnotherGame.iso')
        self.file('Downloads/Puzzle.v1.2.7z')
        self.file('Downloads/Game_Data/StreamingAssets/audio.rar')
        first=self.file('Downloads/新游戏.part01.exe',b'1'*8192)
        self.file('Downloads/新游戏.part02.rar',b'2'*8192)
        self.file('Downloads/Orphan.part01.exe')
        for name,member in [('Other.zip','Other/Game.exe'),('Notes.zip','notes.txt')]:
            with zipfile.ZipFile(self.root/'Downloads'/name,'w') as archive:
                archive.writestr(member,b'game')
        self.lib.scan()
        usage=self.lib.measure()['roots'][0]
        by_name={a['title']:a for a in usage['archives']}
        self.assertEqual(set(by_name),{'Other','新游戏'})
        group=by_name['新游戏']
        self.assertEqual(group['parts'],2)
        self.assertGreaterEqual(group['bytes'],16384)
        self.assertEqual(self.root/group['name'],first)
        with patch('desktop_library.os.startfile') as open_dir:
            self.lib.reveal_storage(str(self.root),'Puzzle')
            open_dir.assert_called_once_with(str(installed.parent),'explore')
        with patch('desktop_library.subprocess.Popen') as explorer:
            self.lib.reveal_storage(str(self.root),group['name'])
            self.assertIn('/select,"'+str(first)+'"',explorer.call_args.args[0])
            with self.assertRaises(ValueError):
                self.lib.reveal_storage(str(self.root),'../elsewhere')
            first.unlink()
            with self.assertRaises(ValueError):
                self.lib.reveal_storage(str(self.root),group['name'])
