"""Full-screen OpenCode-style workspace; optional prompt_toolkit dependency."""
import json
from pathlib import Path

from terminal_ui import clean


class Session:
    def __init__(self, check, demo):
        self.check = check
        self.demo = demo
        self.reference = None
        self.source = 'No reference loaded'
        self.latest = None
        self.mode = 'answer'
        self.text = ''

    def execute(self, value):
        value = value.strip()
        command, _, argument = value.partition(' ')
        argument = argument.strip().strip('"')
        if command in ('/quit', '/exit'):
            return False
        try:
            if command == '/demo':
                self.latest = self.demo()
                self.text = self.render(self.latest)
            elif command == '/reference':
                if not argument:
                    raise ValueError('Usage: /reference PATH, or /policy to paste a policy.')
                loaded = Path(argument).expanduser().read_text(encoding='utf-8-sig')
                self.check(loaded, 'Validation.')
                self.reference, self.source = loaded, argument
                self.mode = 'answer'
                self.text = 'Reference loaded. Paste an answer below, then press Enter to check it.'
            elif command == '/policy':
                self.mode = 'policy'
                self.text = 'Paste a reference policy below. Alt+Enter adds a line. Enter loads it.'
            elif command == '/help':
                self.text = ('COMMANDS\n\n/demo                 Run three example cases\n'
                             '/reference PATH       Load a UTF-8 policy file\n'
                             '/policy               Paste a reference policy\n'
                             '/answer PATH          Check an answer file\n'
                             '/check                Switch to answer entry\n'
                             '/save PATH            Save latest JSON (new file only)\n'
                             '/new                  Clear the workspace\n'
                             '/quit                 Exit\n\n'
                             'Enter submits  |  Alt+Enter adds a line\n'
                             'Tab completes commands  |  Ctrl+P opens commands\n'
                             'PageUp / PageDown scroll the review  |  Ctrl+C clears input')
            elif command == '/new':
                self.reference, self.latest = None, None
                self.source, self.text, self.mode = 'No reference loaded', '', 'answer'
            elif command == '/save':
                if self.latest is None or not argument:
                    raise ValueError('Run a check first, then use /save PATH.')
                with Path(argument).expanduser().open('x', encoding='utf-8') as file:
                    json.dump(self.latest, file, indent=2, ensure_ascii=False)
                self.text += '\n\nSaved: ' + argument
            elif command == '/check':
                self.mode = 'answer'
                self.text = 'Paste an answer below. Enter checks it against the loaded policy.'
            elif command.startswith('/') and command != '/answer':
                raise ValueError('Unknown command. Press Ctrl+P for commands.')
            elif self.mode == 'policy' and command != '/answer':
                self.check(value, 'Validation.')
                self.reference, self.source = value, 'Pasted policy'
                self.mode = 'answer'
                self.text = 'Reference loaded. Paste an answer below to check it.'
            else:
                if self.reference is None:
                    raise ValueError('Load a policy with /reference PATH or /policy first.')
                if command == '/answer':
                    if not argument:
                        raise ValueError('Usage: /answer PATH')
                    value = Path(argument).expanduser().read_text(encoding='utf-8-sig')
                self.latest = self.check(self.reference, value)
                self.text = self.render(self.latest)
        except (OSError, UnicodeError, ValueError) as error:
            self.text = 'Error: ' + str(error)
        return True

    @staticmethod
    def render(output):
        lines = []
        for report in output if isinstance(output, list) else [output]:
            lines += [report.get('name', 'Claim review').replace('_', ' ').upper(), '']
            counts = report['summary']
            lines += ['  '.join(f'{counts[label]} {label}' for label in counts), '']
            for index, claim in enumerate(report['claims'], 1):
                lines += [f"[{index:02}] {claim['verdict'].upper()}", claim['claim'], '',
                          'Evidence: ' + (claim['evidence'] or 'No matching evidence found.'),
                          claim['reason'], '', '']
        lines += ['Review uncertain claims manually. Unsupported does not mean false.']
        return clean('\n'.join(lines))


def build_app(session, no_color=False, **kwargs):
    from prompt_toolkit import Application
    from prompt_toolkit.application.current import get_app
    from prompt_toolkit.completion import WordCompleter
    from prompt_toolkit.filters import Condition
    from prompt_toolkit.key_binding import KeyBindings
    from prompt_toolkit.layout import HSplit, VSplit, Window, Layout, ConditionalContainer
    from prompt_toolkit.layout.controls import FormattedTextControl
    from prompt_toolkit.layout.dimension import Dimension
    from prompt_toolkit.styles import Style
    from prompt_toolkit.widgets import TextArea
    from prompt_toolkit.lexers import Lexer

    class VerdictLexer(Lexer):
        def lex_document(self, document):
            def line_tokens(index):
                line = document.lines[index]
                style = ''
                if line.startswith('['):
                    style = ('class:unsupported' if 'UNSUPPORTED' in line else
                             'class:uncertain' if 'UNCERTAIN' in line else 'class:supported')
                elif line.startswith('Evidence:'):
                    style = 'class:muted'
                return [(style, line)]
            return line_tokens

    commands = ['/demo', '/reference', '/policy', '/answer', '/check', '/save', '/new', '/help', '/quit']
    editor = TextArea(height=3, multiline=True, prompt='  > ', wrap_lines=True,
                      style='class:composer', completer=WordCompleter(commands))
    review = TextArea(read_only=True, scrollbar=True, wrap_lines=True, style='class:body', lexer=VerdictLexer())
    keys = KeyBindings()

    @keys.add('enter')
    def submit(event):
        value = editor.text
        if not value.strip():
            return
        if not session.execute(value):
            event.app.exit()
            return
        editor.text = ''
        review.text = clean(session.text)
        review.buffer.cursor_position = 0

    @keys.add('escape', 'enter')
    def newline(event):
        editor.buffer.insert_text('\n')

    @keys.add('c-p')
    def palette(event):
        session.execute('/help')
        review.text = session.text

    @keys.add('c-c')
    def cancel(event):
        editor.text = ''

    @keys.add('c-d')
    def quit_app(event):
        event.app.exit()

    @keys.add('pageup')
    def page_up(event):
        review.buffer.cursor_up(count=10)

    @keys.add('pagedown')
    def page_down(event):
        review.buffer.cursor_down(count=10)

    def home():
        return [('class:logo', '\n\n     G R O U N D E D\n'),
                ('class:muted', '\n     Check the claim. Trace the evidence.\n\n'
                 '     Load a policy, then paste an answer.\n'
                 '     /demo to explore    /policy to begin\n')]

    def context():
        return [('class:accent', '\n  Context\n\n'),
                ('', '  Reference\n'), ('class:muted', '  ' + clean(session.source) + '\n\n'),
                ('', '  Engine\n'), ('class:muted', '  Deterministic / local\n  No API key\n\n'),
                ('', '  Review\n'), ('class:muted', '  Evidence per claim\n  Abstains when uncertain\n')]

    has_text = Condition(lambda: bool(session.text))
    home_panel = HSplit([Window(), Window(FormattedTextControl(home), height=12, align='CENTER'), Window()])
    body = HSplit([ConditionalContainer(home_panel, filter=~has_text),
                   ConditionalContainer(review, filter=has_text)])
    sidebar = ConditionalContainer(
        Window(FormattedTextControl(context), width=28, wrap_lines=True, style='class:sidebar'),
        filter=Condition(lambda: get_app().output.get_size().columns >= 110))
    root = HSplit([
        Window(FormattedTextControl([('class:accent', '  grounded'), ('class:muted', ' / claim review')]), height=1),
        VSplit([body, sidebar]),
        Window(height=1),
        Window(FormattedTextControl(lambda: [('class:accent', '  Policy' if session.mode == 'policy' else '  Check'),
                                             ('class:muted', '   Deterministic  /  Local')]), height=1, style='class:composer'),
        editor,
        Window(FormattedTextControl('  enter submit   alt+enter newline   tab complete   ctrl+p commands'), height=1, style='class:muted'),
        Window(FormattedTextControl(lambda: '  ' + clean(str(Path.cwd())) + '    /    ctrl+d exit'), height=1, style='class:footer'),
    ])
    style = Style.from_dict({
        '': 'bg:#141414 #eeeeee', 'body': 'bg:#141414 #eeeeee',
        'logo': 'bold #eeeeee', 'accent': '#fab283', 'muted': '#999999',
        'supported': 'bold #7fd88f', 'uncertain': 'bold #f5cf8c', 'unsupported': 'bold #e06c75',
        'composer': 'bg:#202020 #eeeeee', 'sidebar': 'bg:#191919 #eeeeee',
        'footer': 'bg:#191919 #999999', 'scrollbar.background': 'bg:#202020',
        'scrollbar.button': 'bg:#555555', 'completion-menu.completion': 'bg:#252525 #eeeeee',
        'completion-menu.completion.current': 'bg:#fab283 #141414',
    })
    return Application(layout=Layout(root, focused_element=editor), key_bindings=keys,
                       style=Style([]) if no_color else style, full_screen=True,
                       mouse_support=True, **kwargs)


def run(check, demo, no_color=False):
    build_app(Session(check, demo), no_color=no_color).run()
