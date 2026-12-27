"""Cached startup and interaction during a slow directory scan."""
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
from threading import Event
from unittest.mock import patch

from desktop_library import Library, exe_files


class StartupTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name) / 'profile'
        self.root = Path(temp.name) / 'Games'
        self.root.mkdir()
        self.exe = self.root / 'Puzzle' / 'Puzzle.exe'
        self.seed = {'roots': [str(self.root)], 'games': [
            {'title': 'Puzzle', 'zh': '拼图', 'paths': [str(self.exe)]}
        ]}
        self.lib = Library(self.seed, self.home)

    def install(self):
        self.exe.parent.mkdir()
        self.exe.touch()
        self.lib.scan()

    def test_legacy_cache_is_readable_before_first_refresh(self):
        self.home.mkdir()
        self.lib.file.write_text(json.dumps(self.seed), encoding='utf8')
        with patch('desktop_library.exe_files') as walk:
            cached = Library(self.seed, self.home).view()
            walk.assert_not_called()
        self.assertTrue(cached['scanDue'])
        self.assertEqual(cached['games'][0]['paths'], [str(self.exe)])

    def test_empty_scan_is_fresh_for_six_hours(self):
        self.assertFalse(Library({'roots': [], 'games': []}, self.home).view()['scanDue'])
        self.assertTrue(self.lib.view()['scanDue'])
        self.lib.scan()
        restored = Library(self.seed, self.home)
        scanned = restored.state['lastScanAt']
        for age, expected in [(0, False), (6*3600-1, False), (6*3600, True)]:
            with self.subTest(age=age), patch('desktop_library.time.time', return_value=scanned+age):
                self.assertEqual(restored.view()['scanDue'], expected)

    def test_offline_root_keeps_cached_games_and_retries_on_restart(self):
        self.install()
        self.root.rename(self.root.with_name('Disconnected'))
        self.lib.scan()
        cached = Library(self.seed, self.home).view()
        self.assertTrue(cached['scanDue'])
        self.assertEqual(cached['games'][0]['paths'], [str(self.exe)])

    def test_automatic_retry_walks_only_offline_root_and_does_not_delay_full_scan(self):
        self.install()
        other = self.root.with_name('Removable')
        self.lib.state['roots'].append(str(other))
        self.lib.scan()
        scanned = self.lib.state['lastScanAt']
        other.mkdir()
        (other / 'Puzzle.exe').touch()
        with patch('desktop_library.exe_files', wraps=exe_files) as walk:
            result = self.lib.scan(automatic=True)
            walk.assert_called_once_with(other, None)
            self.assertEqual(len(result['games'][0]['paths']), 2)
            self.assertFalse(result['scanDue'])
            self.assertEqual(result['lastScanAt'], scanned)
            self.lib.scan(automatic=True)
            self.assertEqual(walk.call_count, 1)
            self.lib.scan()
            self.assertEqual(walk.call_count, 3)

    def test_failed_scan_preserves_cache_and_timestamp(self):
        self.install()
        before = deepcopy(self.lib.state)
        with patch('desktop_library.exe_files', side_effect=RuntimeError('interrupted')):
            with self.assertRaises(RuntimeError):
                self.lib.scan()
        self.assertEqual(self.lib.state, before)
        self.assertEqual(Library(self.seed, self.home).state, before)
        self.exe.unlink()
        with patch('desktop_library.atomic_json', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                self.lib.scan()
        self.assertEqual(self.lib.state, before)

    def test_launch_and_favorite_while_scan_is_blocked(self):
        self.install()
        new = self.root / 'New' / 'New.exe'
        new.parent.mkdir()
        new.touch()
        scanning, resume = Event(), Event()

        def slow_walk(*args, **kwargs):
            scanning.set()
            self.assertTrue(resume.wait(10))
            return exe_files(*args, **kwargs)

        with patch('desktop_library.exe_files', slow_walk), patch('desktop_library.subprocess.Popen') as launch:
            with ThreadPoolExecutor(max_workers=2) as pool:
                refresh = pool.submit(self.lib.scan)
                try:
                    self.assertTrue(scanning.wait(3))
                    opened = pool.submit(self.lib.launch, 'Puzzle').result(timeout=3)
                    launch.assert_called_once()
                    pool.submit(self.lib.setting, 'favorites', 'Puzzle', True).result(timeout=3)
                finally:
                    resume.set()
                result = refresh.result(timeout=3)
        for view in (result, Library(self.seed, self.home).view()):
            games = {game['title']: game for game in view['games']}
            self.assertEqual(games['New']['paths'], [str(new)])
            self.assertEqual(view['favorites'], ['Puzzle'])
            self.assertEqual(games['Puzzle']['lastOpened'], opened['lastOpened'])
            self.assertTrue(games['Puzzle']['entries'][0]['preferred'])

    def test_storage_analysis_does_not_block_library_interactions(self):
        self.install()
        measuring, resume = Event(), Event()

        def slow_measure(catalog):
            measuring.set()
            self.assertTrue(resume.wait(10))
            return {'roots': [], 'measured': 'now'}

        with patch('desktop_library.measure_storage', slow_measure), ThreadPoolExecutor(2) as pool:
            job = pool.submit(self.lib.measure)
            try:
                self.assertTrue(measuring.wait(3))
                pool.submit(self.lib.setting, 'favorites', 'Puzzle', True).result(timeout=3)
            finally:
                resume.set()
            self.assertEqual(job.result(timeout=3)['measured'], 'now')
        self.assertEqual(Library(self.seed, self.home).view()['favorites'], ['Puzzle'])
