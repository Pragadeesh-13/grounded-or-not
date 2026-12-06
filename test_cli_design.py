import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

from checker import check
from tui import Session
from cli_commands import help_text

ROOT = Path(__file__).parent


class CLIDesignTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(ROOT / 'checker.py'), *args],
                              capture_output=True, text=True)

    def test_help_and_version_are_successful_stdout(self):
        result = self.run_cli('--help')
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, '')
        self.assertIn('Examples:', result.stdout)
        self.assertIn('Exit codes:', result.stdout)
        self.assertIn('NO_COLOR', result.stdout)
        result = self.run_cli('--version')
        self.assertEqual(result.returncode, 0)
        self.assertIn('Grounded 1.1.0', result.stdout)

    def test_json_has_no_banners_and_errors_do_not_pollute_stdout(self):
        result = self.run_cli('--demo')
        self.assertEqual(len(json.loads(result.stdout)), 3)
        self.assertEqual(result.stderr, '')
        result = self.run_cli('--reference', str(ROOT / 'missing-policy.txt'),
                              '--answer', str(ROOT / 'examples/answer.txt'))
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, '')
        self.assertIn('File not found:', result.stderr)
        self.assertIn('Check the path', result.stderr)

    def test_typo_suggestion_and_command_specific_help(self):
        session = Session(check, lambda: [])
        session.execute('/refernce')
        self.assertIn('Did you mean /reference?', session.text)
        session.execute('/help reference')
        self.assertIn('Usage: /reference PATH', session.text)
        self.assertIn('examples/policy.txt', session.text)
        self.assertIn('/clear', help_text())


if __name__ == '__main__':
    unittest.main()
