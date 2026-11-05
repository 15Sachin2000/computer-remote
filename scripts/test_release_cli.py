"""Exercise the publisher's fetch helper with the pinned, real Vercel CLI.

Uses a loopback HTTP server and a dummy bypass value, never cloud credentials.
Run with VERCEL_CLI pointing at the installed vercel executable.
"""
import http.server
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading
import unittest

SCRIPT = Path(__file__).with_name('publish_preview.sh').read_text()


class ReleaseCliTests(unittest.TestCase):
    def test_staged_fetch_real_cli(self):
        helper = re.search(r'staged_fetch\(\) \{.*?\n\}', SCRIPT, re.S).group()
        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                self.send_response(404 if self.path == '/missing' else 200)
                self.send_header('Content-Type', 'application/vnd.android.package-archive')
                self.send_header('Content-Disposition', 'attachment; filename=app.apk')
                self.end_headers()
                self.wfile.write(b'fixture-apk\x00\xff')

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'deployment').mkdir()
            executable = shutil.which(os.environ.get('VERCEL_CLI', 'vercel'))
            self.assertIsNotNone(executable, 'Install vercel@65.11.0 before running this test')
            (root / 'bin').mkdir()
            wrapper = root / 'bin/vercel'
            wrapper.write_text('#!/bin/sh\nexec "$VERCEL_CLI" "$@"\n')
            wrapper.chmod(0o755)
            with http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
                threading.Thread(target=server.serve_forever, daemon=True).start()
                env = dict(os.environ, VERCEL_CLI=executable,
                           PATH=str(root / 'bin') + os.pathsep + os.environ['PATH'],
                           VERCEL_TOKEN='fixturetoken', VERCEL_AUTOMATION_BYPASS_SECRET='fixture-bypass',
                           VERCEL_TELEMETRY_DISABLED='1')
                try:
                    for path, success in [('/downloads/app.apk', True), ('/missing', False)]:
                        command = helper + '\nstaged_fetch "$1" --output "$2" --dump-header "$3"'
                        result = subprocess.run(['bash', '-c', 'url="$4"\n' + command, 'test',
                                                 path, str(root / 'app.apk'), str(root / 'headers'),
                                                 f'http://127.0.0.1:{server.server_port}'],
                                                cwd=root, env=env, capture_output=True, text=True, timeout=30)
                        if success:
                            self.assertEqual(result.returncode, 0, result.stderr)
                            self.assertEqual((root / 'app.apk').read_bytes(), b'fixture-apk\x00\xff')
                            self.assertIn('Content-Disposition: attachment', (root / 'headers').read_text())
                        else:
                            self.assertNotEqual(result.returncode, 0)
                            self.assertIn('404', result.stderr)
                finally:
                    server.shutdown()


if __name__ == '__main__':
    unittest.main()
