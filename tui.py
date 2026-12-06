"""Full-screen transcript terminal; optional prompt_toolkit dependency."""
import json
from pathlib import Path

from terminal_ui import clean
from cli_commands import COMMANDS, help_text, unknown_command, file_error


def ascii_wordmark():
    """Dollar-stroke wordmark drawn as text so it remains sharp in terminals."""
    glyphs = {
        'G': (' $$$ ', '$    ', '$ $$ ', '$  $ ', ' $$$ '),
        'R': ('$$$$ ', '$   $', '$$$$ ', '$  $ ', '$   $'),
        'O': (' $$$ ', '$   $', '$   $', '$   $', ' $$$ '),
        'U': ('$   $', '$   $', '$   $', '$   $', ' $$$ '),
        'N': ('$   $', '$$  $', '$ $ $', '$  $$', '$   $'),
        'D': ('$$$$ ', '$   $', '$   $', '$   $', '$$$$ '),
        'E': ('$$$$$', '$    ', '$$$$ ', '$    ', '$$$$$'),
    }
    word = 'GROUNDED'
    rows = [' ' + ' '.join('_____' for _ in word)]
    rows += ['|' + ' '.join(glyphs[letter][row] for letter in word) + '|' for row in range(5)]
    rows += [' ' + ' '.join('-----' for _ in word)]
    return '\n'.join(rows)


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
                self.text = help_text(argument)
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
                raise ValueError(unknown_command(command))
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
            self.text = 'Error: ' + file_error(error)
        return True

    @staticmethod
    def render(output):
        lines = []
        for report in output if isinstance(output, list) else [output]:
            lines += [report.get('name', 'Claim review').replace('_', ' ').upper(), '']
            counts = report['summary']
            lines += ['   /   '.join(f'{counts[label]} {label}' for label in counts), '']
            for index, claim in enumerate(report['claims'], 1):
                lines += [f"[{index:02}] {claim['verdict'].upper()}",
                          '  ' + claim['claim'], '',
                          '  Evidence: ' + (claim['evidence'] or 'No matching evidence found.'),
                          '  Reason: ' + claim['reason'], '']
        lines += ['Review uncertain claims manually. Unsupported does not mean false.']
        return clean('\n'.join(lines))


def build_app(session, no_color=False, **kwargs):
    from prompt_toolkit import Application
    from prompt_toolkit.completion import WordCompleter
    from prompt_toolkit.filters import Condition
    from prompt_toolkit.application.current import get_app
    from prompt_toolkit.key_binding import KeyBindings
    from prompt_toolkit.layout import HSplit, VSplit, Window, Layout, FloatContainer, Float, ConditionalContainer
    from prompt_toolkit.layout.controls import FormattedTextControl
    from prompt_toolkit.layout.menus import CompletionsMenu
    from prompt_toolkit.history import InMemoryHistory
    from prompt_toolkit.styles import Style, DynamicStyle
    from prompt_toolkit.widgets import TextArea, Frame
    from prompt_toolkit.lexers import Lexer

    class VerdictLexer(Lexer):
        def lex_document(self, document):
            def line_tokens(index):
                line = document.lines[index]
                style = ''
                if line and set(line) == {'\u2500'}:
                    style = 'class:border'
                elif line.startswith('Error:'):
                    style = 'class:unsupported'
                elif line.startswith('> '):
                    style = 'class:command'
                elif line.startswith(('  /', 'GROUNDED', 'CLAIM REVIEW', 'SUPPORTED', 'UNSUPPORTED', 'IN BETWEEN')):
                    style = 'class:accent'
                elif line.startswith('['):
                    style = ('class:unsupported' if 'UNSUPPORTED' in line else
                             'class:uncertain' if 'UNCERTAIN' in line else 'class:supported')
                elif line.lstrip().startswith(('Evidence:', 'Reason:')):
                    style = 'class:muted'
                return [(style, line)]
            return line_tokens

    commands = list(COMMANDS)
    editor = TextArea(height=3, multiline=True, prompt='> ', wrap_lines=True,
                      style='class:composer', completer=WordCompleter(commands, sentence=True, meta_dict={command: info[0] for command, info in COMMANDS.items()}),
                      complete_while_typing=True, history=InMemoryHistory())
    review = TextArea(read_only=True, scrollbar=True, wrap_lines=True,
                      style='class:body', lexer=VerdictLexer())
    history = []
    theme = ['dark']
    welcome = ''

    review.text = welcome

    def append(text, separate=False):
        divider = ''
        if separate and review.text:
            from prompt_toolkit.application.current import get_app
            width = max(1, review.window.render_info.window_width - 1) if review.window.render_info else 40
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
        append('> ' + value, separate=True)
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

    @keys.add('escape')
    def close_completion(event):
        editor.buffer.cancel_completion()

    @keys.add('?', filter=Condition(lambda: not editor.text))
    def show_help(event):
        session.execute('/help')
        append(session.text)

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

    def large_logo():
        size = get_app().output.get_size()
        return size.columns >= 56 and size.rows >= 28

    def header():
        return [('class:logo', ascii_wordmark())] if large_logo() else [('class:title', 'GROUNDED')]


    def count(label):
        if session.latest is None:
            return [('class:muted', '  --')]
        reports = session.latest if isinstance(session.latest, list) else [session.latest]
        total = sum(report['summary'][label] for report in reports)
        suffix = ' example claims' if isinstance(session.latest, list) else ' claims'
        return [('class:' + label, f'  {total}'), ('', suffix)]

    stats = VSplit([
        Frame(Window(FormattedTextControl(lambda: count('supported')), height=1), title='Supported'),
        Frame(Window(FormattedTextControl(lambda: count('uncertain')), height=1), title='Uncertain'),
        Frame(Window(FormattedTextControl(lambda: count('unsupported')), height=1), title='Unsupported'),
    ], padding=1, height=3)
    reference_panel = Frame(Window(FormattedTextControl(lambda: clean(session.reference or
        'No policy loaded.\n\n/reference PATH\nor /policy to begin.')), wrap_lines=True), title='Reference')
    context_panel = Frame(Window(FormattedTextControl(lambda: [
        ('class:accent', 'Source\n'), ('', clean(session.source) + '\n\n'),
        ('class:accent', 'Input mode\n'), ('', 'Policy' if session.mode == 'policy' else 'Answer'),
    ]), wrap_lines=True), title='Session', height=8)
    sidebar = ConditionalContainer(HSplit([reference_panel, context_panel], padding=1, width=30),
        filter=Condition(lambda: get_app().output.get_size().columns >= 100))
    panels = VSplit([Frame(review, title='Review transcript'), sidebar], padding=1)
    footer = Window(FormattedTextControl('? for help'), height=1, style='class:footer')
    workspace = HSplit([
        Window(height=1),
        Window(FormattedTextControl(header), height=lambda: 7 if large_logo() else 1, style='class:body'),
        Window(height=1),
        stats,
        Window(height=1),
        panels,
        Window(height=1, char='\u2500', style='class:border'),
        editor,
        footer,
    ])
    root = FloatContainer(content=VSplit([Window(width=2), workspace, Window(width=2)], style='class:body'),
                          floats=[Float(xcursor=True, ycursor=True,
                      content=CompletionsMenu(max_height=9, scroll_offset=1))])
    style = Style.from_dict({
        '': 'bg:#1000a8 #eeeeff', 'body': 'bg:#1000a8 #eeeeff',
        'frame.border': '#9298df', 'frame.label': 'bold #39ff14',
        'title': 'bold #eeeeff', 'notice': '#39ff14',
        'command': 'bold #00ffff', 'border': '#9298df',
        'logo': 'bold #39ff14', 'accent': '#39ff14', 'muted': '#b7b9ed',
        'supported': 'bold #39ff14', 'uncertain': 'bold #ffff55', 'unsupported': 'bold #ff9f91',
        'composer': 'bg:#1000a8 #eeeeff', 'sidebar': 'bg:#1000a8 #eeeeff',
        'footer': 'bg:#1000a8 #00ffff', 'scrollbar.background': 'bg:#1000a8',
        'scrollbar.button': 'bg:#9298df', 'completion-menu.completion': 'bg:#1000a8 #00ffff',
        'completion-menu': 'bg:#1000a8 #eeeeff',
        'completion-menu.meta.completion': 'bg:#1000a8 #eeeeff',
        'completion-menu.meta.completion.current': 'bg:#1000a8 #39ff14',
        'completion-menu.completion.current': 'bg:#39ff14 #000000',
    })
    light_style = Style.from_dict({
        'title': 'bold #785d00', 'notice': '#785d00', 'logo': 'bold #785d00',
        '': 'bg:#fffbed #292513', 'body': 'bg:#fffbed #292513',
        'frame.border': '#b59a42', 'frame.label': 'bold #785d00',
        'command': 'bold #292513', 'accent': '#785d00', 'muted': '#797159',
        'border': '#b59a42', 'composer': 'bg:#f1e7bd #292513',
        'footer': 'bg:#fffbed #797159', 'supported': '#27703c',
        'uncertain': '#816000', 'unsupported': '#b12d4b',
        'completion-menu.completion': 'bg:#f1e7bd #292513',
        'completion-menu.completion.current': 'bg:#785d00 #ffffff',
    })
    return Application(layout=Layout(root, focused_element=editor), key_bindings=keys,
                       style=DynamicStyle(lambda: Style([]) if no_color else (light_style if theme[0] == 'light' else style)), full_screen=True,
                       mouse_support=True, **kwargs)


def run(check, demo, no_color=False):
    build_app(Session(check, demo), no_color=no_color).run()
