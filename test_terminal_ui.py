import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from checker import check
from terminal_ui import Terminal, interactive

ROOT = Path(__file__).parent


class TerminalTests(unittest.TestCase):
    def test_pretty_mode_has_evidence_and_no_ansi_when_disabled(self):
        result = subprocess.run([sys.executable, str(ROOT / 'checker.py'), '--demo',
                                 '--format', 'pretty', '--no-color'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        for label in ('GROUNDED', '[01] SUPPORTED', 'UNCERTAIN', 'UNSUPPORTED', 'Evidence:'):
            self.assertIn(label, result.stdout)
        self.assertNotIn('\x1b', result.stdout)

    def test_explicit_json(self):
        result = subprocess.run([sys.executable, str(ROOT / 'checker.py'), '--demo',
                                 '--format', 'json'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(json.loads(result.stdout)), 3)

    def test_interactive_load_check_save_and_recover_from_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            policy = Path(directory) / 'my policy.txt'
            saved = Path(directory) / 'result.json'
            policy.write_text('Refunds take 5 days.', encoding='utf-8')
            commands = ['/check', '/unknown', f'/reference "{policy}"', '/check',
                        'Refunds take 5 days.', '.end', f'/save {saved}',
                        f'/save {saved}', '/quit']
            output = io.StringIO()
            with patch('builtins.input', side_effect=commands), contextlib.redirect_stdout(output):
                interactive(check, lambda: [], Terminal(color=False))
            self.assertEqual(json.loads(saved.read_text(encoding='utf-8'))['summary']['supported'], 1)
            self.assertIn('Load a policy first', output.getvalue())
            self.assertIn('Unknown command', output.getvalue())
            self.assertIn('Session closed', output.getvalue())

    def test_untrusted_content_cannot_emit_terminal_controls(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            Terminal(color=False).report(check('Hello.', '\x1b[2JHello.'))
        self.assertNotIn('\x1b', output.getvalue())

    def test_no_arguments_without_terminal_has_actionable_error(self):
        result = subprocess.run([sys.executable, str(ROOT / 'checker.py')], input='',
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn('Interactive mode requires a terminal', result.stderr)


if __name__ == '__main__':
    unittest.main()
