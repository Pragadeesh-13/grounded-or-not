"""Command reference shared by full-screen help and completion."""
from difflib import get_close_matches

COMMANDS = {
    '/reference': ('Load a policy file', '/reference PATH', '/reference examples/policy.txt'),
    '/policy': ('Paste a policy', '/policy', 'Submit /policy, then paste the policy and press Enter.'),
    '/answer': ('Check an answer file', '/answer PATH', '/answer examples/answer.txt'),
    '/check': ('Switch to answer entry', '/check', 'Paste an answer and press Enter. Alt+Enter inserts a line.'),
    '/demo': ('Run the three examples', '/demo', '/demo'),
    '/save': ('Save the latest result as JSON', '/save PATH', '/save results.json (the file must not already exist)'),
    '/clear': ('Clear the transcript; keep the policy', '/clear', 'Ctrl+L also clears the transcript.'),
    '/new': ('Clear the transcript and policy', '/new', 'Start a new review with no policy loaded.'),
    '/welcome': ('Show the getting-started guide', '/welcome', '/welcome'),
    '/history': ('List commands from this session', '/history', 'Up/Down recall commands. History is not stored on disk.'),
    '/theme': ('Switch dark/light themes', '/theme', 'NO_COLOR or --no-color disables theme colors.'),
    '/help': ('Show help or help for a command', '/help [COMMAND]', '/help reference'),
    '/quit': ('Exit the session', '/quit', 'Ctrl+D also exits.'),
}


def help_text(topic=''):
    if topic:
        command = '/' + topic.lstrip('/')
        if command not in COMMANDS:
            raise ValueError(unknown_command(command))
        description, usage, example = COMMANDS[command]
        return f'{description}\n\nUsage: {usage}\n\nExample\n  {example}'
    groups = [('START', ['/reference', '/policy', '/demo']),
              ('REVIEW', ['/answer', '/check', '/save']),
              ('SESSION', ['/clear', '/new', '/welcome', '/history', '/theme', '/help', '/quit'])]
    lines = ['COMMANDS', 'Check answer claims against a reference policy.', '',
             'Quick start', '  /reference examples/policy.txt', '  /answer examples/answer.txt', '']
    for name, commands in groups:
        lines += [name]
        lines += [f'  {COMMANDS[command][1]:<23} {COMMANDS[command][0]}' for command in commands]
        lines += ['']
    lines += ['Enter submits | Alt+Enter adds a line | Tab completes',
              'PageUp/PageDown scroll | Ctrl+C clears input | Ctrl+D exits',
              'More help: /help reference']
    return '\n'.join(lines)


def unknown_command(command):
    candidates = get_close_matches(command, COMMANDS, n=1, cutoff=0.6)
    hint = f' Did you mean {candidates[0]}?' if candidates else ''
    return f'Unknown command: {command}.{hint} Use /help for commands.'


def file_error(error):
    if isinstance(error, FileNotFoundError):
        return f'File not found: {error.filename}. Check the path; paths with spaces are supported.'
    if isinstance(error, FileExistsError):
        return f'File already exists: {error.filename}. Choose a new output path; existing files are never overwritten.'
    if isinstance(error, PermissionError):
        return f'Cannot access: {error.filename}. Check file permissions or choose a writable location.'
    return str(error)
