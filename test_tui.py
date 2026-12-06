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

    def test_transcript_history_theme_and_clear(self):
        try:
            from prompt_toolkit.input import create_pipe_input
            from prompt_toolkit.output import DummyOutput
            from tui import build_app
        except ImportError:
            self.skipTest('Optional UI dependency not installed')
        for commands, expected, absent in (
            ('/help\r/theme\r/history\r/quit\r', 'Theme: light', None),
            ('/help\r/clear\r/welcome\r/quit\r', '> /welcome', 'COMMANDS'),
        ):
            with self.subTest(commands=commands), create_pipe_input() as pipe:
                app = build_app(Session(check, lambda: []), input=pipe, output=DummyOutput())
                pipe.send_text(commands)
                app.run()
                contents = '\n'.join(control.buffer.text for control in app.layout.find_all_controls()
                                     if hasattr(control, 'buffer'))
                self.assertIn(expected, contents)
                if absent:
                    self.assertNotIn(absent, contents)

    def test_composer_remains_visible_at_multiple_terminal_sizes(self):
        try:
            from prompt_toolkit.input import create_pipe_input
            from prompt_toolkit.output import DummyOutput
            from prompt_toolkit.data_structures import Size
            from tui import build_app
        except ImportError:
            self.skipTest('Optional UI dependency not installed')
        for columns, rows in ((48, 20), (100, 32), (160, 45)):
            with self.subTest(columns=columns, rows=rows), create_pipe_input() as pipe:
                class Output(DummyOutput):
                    def get_size(self):
                        return Size(rows=rows, columns=columns)
                frames = []
                app = build_app(Session(check, lambda: []), input=pipe, output=Output())
                def capture(application):
                    screen = application.renderer._last_screen
                    if screen:
                        frames.append('\n'.join(''.join(screen.data_buffer[y][x].char
                                                        for x in range(columns)) for y in range(rows)))
                app.after_render += capture
                pipe.send_text('/quit\r')
                app.run()
                self.assertTrue(any(('GROUNDED' in frame or '$$$$' in frame)
                                    and '? for help' in frame and '>' in frame for frame in frames))

    def test_next_claim_updates_selected_row(self):
        try:
            from prompt_toolkit.input import create_pipe_input
            from prompt_toolkit.output import DummyOutput
            from prompt_toolkit.data_structures import Size
            from tui import build_app
        except ImportError:
            self.skipTest('Optional UI dependency not installed')
        class Output(DummyOutput):
            def get_size(self):
                return Size(rows=45, columns=130)
        result = check('First fact. Second fact.', 'First fact. Second fact.')
        session = Session(check, lambda: [result])
        selected_rows = []
        stage = [0]
        with create_pipe_input() as pipe:
            app = build_app(session, input=pipe, output=Output())
            def capture(application):
                if session.latest is None:
                    return
                if stage[0] == 0:
                    stage[0] = 1
                    pipe.send_text('\x1bOQ')  # F2
                    return
                screen = application.renderer._last_screen
                if screen:
                    for row in screen.data_buffer.values():
                        if any('class:selected' in cell.style for cell in row.values()):
                            selected_rows.append(''.join(row[x].char for x in sorted(row)))
                application.after_render -= capture
                pipe.send_text('/quit\r')
            app.after_render += capture
            pipe.send_text('/demo\r')
            app.run()
        self.assertTrue(any('Second fact.' in row for row in selected_rows))


if __name__ == '__main__':
    unittest.main()
