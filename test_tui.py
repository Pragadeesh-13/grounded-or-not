import unittest
from unittest.mock import patch

from checker import check
from tui import Session


class WorkspaceTests(unittest.TestCase):
    def test_paste_policy_then_answer_and_reset(self):
        session = Session(check, lambda: [])
        session.execute('/policy')
        session.execute('Refunds take 5 days.')
        session.execute('Refunds take 5 days.')
        self.assertEqual(session.latest['summary']['supported'], 1)
        self.assertIn('Evidence:', session.text)
        session.execute('/new')
        self.assertIsNone(session.reference)
        self.assertIsNone(session.latest)
        self.assertEqual(session.text, '')

    def test_error_preserves_reference(self):
        session = Session(check, lambda: [])
        session.execute('/policy')
        session.execute('Refunds take 5 days.')
        session.execute('/reference missing-policy.txt')
        self.assertIn('Error:', session.text)
        self.assertEqual(session.reference, 'Refunds take 5 days.')

    def test_fullscreen_keyboard_submission(self):
        try:
            from prompt_toolkit.input import create_pipe_input
            from prompt_toolkit.output import DummyOutput
            from tui import build_app
        except ImportError:
            self.skipTest('Optional UI dependency not installed')
        session = Session(check, lambda: [])
        with create_pipe_input() as pipe:
            app = build_app(session, input=pipe, output=DummyOutput())
            pipe.send_text('/policy\rRefunds take 5 days.\rRefunds take 5 days.\r/quit\r')
            app.run()
        self.assertEqual(session.latest['summary']['supported'], 1)


if __name__ == '__main__':
    unittest.main()
