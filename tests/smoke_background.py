"""Exercise the real WebView2 bridge with a paused scan and an isolated library.

Run scripts/package_desktop.py --ui-only first. No actual games are started.
"""
import json
import sys
import tempfile
import time
from pathlib import Path
from threading import Event
from unittest.mock import patch

import webview

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from desktop_app import DesktopAPI, Library, PAGE
from desktop_library import exe_files


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        home = Path(directory)
        root = home / 'Games'
        root.mkdir()
        catalog = json.loads((PAGE.parent/'snapshot.json').read_text(encoding='utf8'))
        lib = Library(catalog, home)
        lib.state['roots'] = [str(root)]
        (root/'universe.exe').touch()
        lib.scan()
        lib.state.pop('lastScanAt')  # An existing library from the previous version.
        lib._save()
        (root/'Brotato.exe').touch()
        started, resume, passed = Event(), Event(), Event()

        def paused_scan(*args):
            started.set()
            if not resume.wait(25):
                raise TimeoutError('No response from the UI during scan')
            return exe_files(*args)

        api = DesktopAPI(Library(catalog, home))
        window = api._window = webview.create_window('Gamefolio QA', url=PAGE.as_uri(), js_api=api, hidden=True)

        def wait_for(expression):
            deadline = time.monotonic() + 8
            while time.monotonic() < deadline:
                if window.evaluate_js(expression):
                    return
                time.sleep(.05)
            raise AssertionError(expression)

        def exercise():
            try:
                assert started.wait(15), 'Startup did not refresh a legacy library'
                wait_for("document.querySelectorAll('.card').length === 1 && !document.querySelector('.scan-note').hidden")
                with patch('desktop_library.subprocess.Popen') as launch:
                    window.evaluate_js("document.querySelector('[data-play]').click()")
                    wait_for("document.querySelector('#status').textContent.includes('已启动')")
                    launch.assert_called_once()
                window.evaluate_js("document.querySelector('[data-detail]').click()")
                window.evaluate_js("document.querySelector('[data-fav]').click()")
                wait_for("document.querySelector('[data-fav]').getAttribute('aria-pressed') === 'true'")
                assert not resume.is_set()
                resume.set()
                wait_for("document.querySelectorAll('.card').length === 2 && document.querySelector('.scan-note').hidden")
                saved = json.loads(lib.file.read_text(encoding='utf8'))
                assert saved['favorites'] == ['COCOON'] and saved['lastOpened']['COCOON']
                assert saved['lastScanAt'] and len(saved['games']) == 2
                passed.set()
            finally:
                resume.set()
                window.destroy()

        with patch('desktop_library.exe_files', paused_scan):
            webview.start(exercise, gui='edgechromium', storage_path=str(home/'WebView2'))
        assert passed.is_set(), 'WebView2 interaction failed'
        print('PASS cached launch and favorite through WebView2 during scan, then live refresh')


if __name__ == '__main__':
    main()
