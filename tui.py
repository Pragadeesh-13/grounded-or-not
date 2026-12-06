"""Full-screen transcript terminal; optional prompt_toolkit dependency."""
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
                             '/clear /welcome /history /theme are available in the full-screen UI.\n'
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
    from prompt_toolkit.completion import WordCompleter
    from prompt_toolkit.key_binding import KeyBindings
    from prompt_toolkit.layout import HSplit, Window, Layout, FloatContainer, Float
    from prompt_toolkit.layout.controls import FormattedTextControl
    from prompt_toolkit.layout.menus import CompletionsMenu
    from prompt_toolkit.history import InMemoryHistory
    from prompt_toolkit.styles import Style, DynamicStyle
    from prompt_toolkit.widgets import TextArea
    from prompt_toolkit.lexers import Lexer

    class VerdictLexer(Lexer):
        def lex_document(self, document):
            def line_tokens(index):
                line = document.lines[index]
                style = ''
                if line and set(line) == {'\u2500'}:
                    style = 'class:border'
                elif line.startswith('$ '):
                    style = 'class:command'
                elif line.startswith(('  /', 'GROUNDED', '  ___', ' / __', '| (_', ' \\___')):
                    style = 'class:accent'
                elif line.startswith('['):
                    style = ('class:unsupported' if 'UNSUPPORTED' in line else
                             'class:uncertain' if 'UNCERTAIN' in line else 'class:supported')
                elif line.startswith('Evidence:'):
                    style = 'class:muted'
                return [(style, line)]
            return line_tokens

    commands = ['/demo', '/reference', '/policy', '/answer', '/check', '/save', '/new',
                '/help', '/quit', '/clear', '/welcome', '/history', '/theme']
    editor = TextArea(height=3, multiline=True, prompt='$ ', wrap_lines=True,
                      style='class:composer', completer=WordCompleter(commands, sentence=True),
                      complete_while_typing=True, history=InMemoryHistory())
    review = TextArea(read_only=True, scrollbar=True, wrap_lines=True,
                      style='class:body', lexer=VerdictLexer())
    history = []
    theme = ['dark']
    welcome = (r"""
  ___  ___  ___  _   _ _  _ ___  ___ ___
 / __|| _ \ / _ \| | | | \| |   \| __|   \
| (_ ||   /| (_) | |_| | .` | |) | _|| |) |
 \___||_|_\ \___/ \___/|_|\_|___/|___|___/

GROUNDED / Policy answer checker
Check the claim. Trace the evidence.

Type '/help' to get started.
Tab to autocomplete  -  Up / Down to browse history
""").strip('\n')
    review.text = welcome

    def append(text, separate=False):
        divider = ''
        if separate and review.text:
            from prompt_toolkit.application.current import get_app
            width = max(1, get_app().output.get_size().columns - 2)
            divider = '\u2500' * width + '\n\n'
        review.text = (review.text + '\n\n' + divider + clean(text)).strip('\n')
        review.buffer.cursor_position = len(review.text)

    keys = KeyBindings()

    @keys.add('enter')
    def submit(event):
        value = editor.text
        if not value.strip():
            return
        history.append(value)
        editor.buffer.append_to_history()
        editor.text = ''
        command = value.strip()
        if command == '/clear':
            review.text = welcome
            review.buffer.cursor_position = 0
            return
        append('$ ' + value, separate=True)
        if command == '/welcome':
            append(welcome)
        elif command == '/history':
            append('Command history\n' + '\n'.join(f'{i:>3}  {clean(item)}' for i, item in enumerate(history, 1)))
        elif command == '/theme':
            theme[0] = 'light' if theme[0] == 'dark' else 'dark'
            append('Theme: ' + theme[0])
        else:
            if not session.execute(value):
                event.app.exit()
                return
            if command == '/new':
                review.text = welcome
            else:
                append(session.text)

    @keys.add('escape', 'enter')
    def newline(event):
        editor.buffer.insert_text('\n')

    @keys.add('c-p')
    def palette(event):
        editor.text = '/'
        editor.buffer.start_completion(select_first=False)

    @keys.add('c-c')
    def cancel(event):
        editor.text = ''

    @keys.add('c-l')
    def clear_screen(event):
        review.text = welcome
        review.buffer.cursor_position = 0

    @keys.add('up')
    def previous(event):
        editor.buffer.history_backward()

    @keys.add('down')
    def following(event):
        editor.buffer.history_forward()

    @keys.add('c-d')
    def quit_app(event):
        event.app.exit()

    @keys.add('pageup')
    def page_up(event):
        review.buffer.cursor_up(count=10)

    @keys.add('pagedown')
    def page_down(event):
        review.buffer.cursor_down(count=10)

    root = FloatContainer(content=HSplit([
        review,
        Window(height=1, char='\u2500', style='class:border'),
        editor,
        Window(FormattedTextControl(lambda: [
            ('class:muted', ' tab complete | up/down history | ctrl+l clear'),
            ('class:accent', '    grounded v1.0  |  ' + ('policy' if session.mode == 'policy' else 'check')),
        ]), height=1, style='class:footer'),
    ]), floats=[Float(xcursor=True, ycursor=True,
                      content=CompletionsMenu(max_height=9, scroll_offset=1))])
    style = Style.from_dict({
        '': 'bg:#23222e #ded9df', 'body': 'bg:#23222e #ded9df',
        'command': 'bold #ded9df', 'border': '#76627e',
        'logo': 'bold #d6c357', 'accent': '#d6c357', 'muted': '#928493',
        'supported': 'bold #7fd88f', 'uncertain': 'bold #f5cf8c', 'unsupported': 'bold #e06c75',
        'composer': 'bg:#34313f #eeeeee', 'sidebar': 'bg:#23222e #eeeeee',
        'footer': 'bg:#23222e #928493', 'scrollbar.background': 'bg:#202020',
        'scrollbar.button': 'bg:#555555', 'completion-menu.completion': 'bg:#252525 #eeeeee',
        'completion-menu.completion.current': 'bg:#fab283 #141414',
    })
    light_style = Style.from_dict({
        '': 'bg:#f3eef3 #302637', 'body': 'bg:#f3eef3 #302637',
        'command': 'bold #302637', 'accent': '#816000', 'muted': '#75647b',
        'border': '#92739e', 'composer': 'bg:#e1d6e5 #302637',
        'footer': 'bg:#f3eef3 #75647b', 'supported': '#27703c',
        'uncertain': '#816000', 'unsupported': '#b12d4b',
        'completion-menu.completion': 'bg:#e1d6e5 #302637',
        'completion-menu.completion.current': 'bg:#765b80 #ffffff',
    })
    return Application(layout=Layout(root, focused_element=editor), key_bindings=keys,
                       style=DynamicStyle(lambda: Style([]) if no_color else (light_style if theme[0] == 'light' else style)), full_screen=True,
                       mouse_support=True, **kwargs)


def run(check, demo, no_color=False):
    build_app(Session(check, demo), no_color=no_color).run()
