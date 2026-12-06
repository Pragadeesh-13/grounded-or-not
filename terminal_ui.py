"""Terminal presentation and an interactive session for the grounding checker."""
import json
import os
from pathlib import Path
import re
import shutil
import sys
import textwrap


def clean(value):
    # File contents must not inject terminal control sequences.
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", "", str(value))


class Terminal:
    def __init__(self, color=None):
        self.width = max(30, min(88, shutil.get_terminal_size().columns))
        self.color = sys.stdout.isatty() and "NO_COLOR" not in os.environ and os.environ.get("TERM") != "dumb" if color is None else color
        if self.color and os.name == "nt":
            # Enable ANSI processing on the Windows console when available.
            import ctypes
            handle = ctypes.windll.kernel32.GetStdHandle(-11)
            mode = ctypes.c_ulong()
            if not (ctypes.windll.kernel32.GetConsoleMode(handle, ctypes.byref(mode))
                    and ctypes.windll.kernel32.SetConsoleMode(handle, mode.value | 4)):
                self.color = False

    def paint(self, value, code):
        value = clean(value)
        return f"\033[{code}m{value}\033[0m" if self.color else value

    def paragraph(self, value, prefix="  "):
        for line in textwrap.wrap(clean(value), width=self.width - len(prefix)) or [""]:
            print(prefix + line)

    def banner(self):
        print()
        print(self.paint("  >_ GROUNDED", "1;33"))
        self.paragraph("Check the claim. Trace the evidence.")
        print(self.paint("  " + "-" * (self.width - 4), "2"))
        self.paragraph("Local deterministic checker  /  no API key required")
        print()

    def report(self, output):
        reports = output if isinstance(output, list) else [output]
        for report in reports:
            print(self.paint("  " + report.get("name", "Claim review").replace("_", " ").upper(), "1"))
            counts = report["summary"]
            for label, code in (("supported", "32"), ("uncertain", "33"), ("unsupported", "31")):
                print(self.paint(f"  {counts[label]:>2} {label}", code))
            print()
            for index, claim in enumerate(report["claims"], 1):
                code = {"supported": "32", "uncertain": "33", "unsupported": "31"}[claim["verdict"]]
                print(self.paint(f"  [{index:02}] {claim['verdict'].upper()}", "1;" + code))
                self.paragraph(claim["claim"], "    ")
                print()
                self.paragraph("Evidence: " + (claim["evidence"] or "No matching evidence found."), "    | ")
                self.paragraph(claim["reason"], "    ")
                print()
        self.paragraph("Review uncertain claims manually. Unsupported does not mean false.")
        print()


def interactive(check, demo, terminal):
    terminal.banner()
    terminal.paragraph("/demo                 Try the three example cases")
    terminal.paragraph("/reference PATH       Load a policy file (spaces allowed)")
    terminal.paragraph("/answer PATH          Check an answer file against the loaded policy")
    terminal.paragraph("/check                Paste an answer; finish with a line containing .end")
    terminal.paragraph("/save PATH            Save the latest result as JSON")
    terminal.paragraph("/help                 Show commands")
    terminal.paragraph("/quit                 Exit  |  Ctrl+C cancels the current entry")
    reference = None
    latest = None
    while True:
        try:
            print()
            line = input(terminal.paint("  grounded > ", "1;33")).strip()
            command, _, argument = line.partition(" ")
            argument = argument.strip().strip('"')
            if not line:
                continue
            if command in ("/quit", "/exit"):
                terminal.paragraph("Session closed.")
                return
            if command == "/demo":
                latest = demo()
                terminal.report(latest)
            elif command == "/reference":
                if not argument:
                    raise ValueError("Usage: /reference PATH")
                loaded = Path(argument).expanduser().read_text(encoding="utf-8-sig")
                check(loaded, "Validation.")
                reference = loaded
                terminal.paragraph(f"Reference loaded: {argument} ({len(loaded)} characters)")
            elif command in ("/answer", "/check"):
                if reference is None:
                    raise ValueError("Load a policy first with /reference PATH.")
                if command == "/answer":
                    if not argument:
                        raise ValueError("Usage: /answer PATH")
                    answer = Path(argument).expanduser().read_text(encoding="utf-8-sig")
                else:
                    terminal.paragraph("Paste your answer. Type .end on its own line to check.")
                    lines = []
                    while True:
                        part = input("  | ")
                        if part == ".end":
                            break
                        lines.append(part)
                    answer = "\n".join(lines)
                latest = check(reference, answer)
                terminal.report(latest)
            elif command == "/save":
                if latest is None:
                    raise ValueError("Run a check or /demo before saving.")
                if not argument:
                    raise ValueError("Usage: /save PATH")
                destination = Path(argument).expanduser()
                # Avoid silently overwriting a policy or an earlier result.
                with destination.open("x", encoding="utf-8") as file:
                    json.dump(latest, file, indent=2, ensure_ascii=False)
                terminal.paragraph(f"Saved: {argument}")
            elif command == "/help":
                terminal.paragraph("/demo | /reference PATH | /answer PATH | /check | /save PATH | /quit")
            else:
                raise ValueError("Unknown command. Use /help to see available commands.")
        except EOFError:
            print()
            return
        except KeyboardInterrupt:
            print()
            terminal.paragraph("Entry cancelled. Use /quit to exit.")
        except (OSError, UnicodeError, ValueError) as error:
            terminal.paragraph(f"Error: {error}")
