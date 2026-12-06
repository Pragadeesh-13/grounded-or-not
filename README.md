# Grounded or not

A small, deterministic checker for a support answer against a reference policy.
Python 3.10+. The checker and JSON CLI use only the standard library.
The optional full-screen interface uses prompt_toolkit. No API keys or model downloads.

Run all three original examples with one command:

```sh
python checker.py --demo
```

Check your own UTF-8 files (also accepts a UTF-8 BOM):

```sh
python checker.py --reference examples/policy.txt --answer examples/answer.txt
```

Run the tests:

```sh
python -m unittest -v
```

Or call the function:

```python
from checker import check

result = check("Refunds take 5 days.", "Refunds take 5 days.")
print(result["claims"][0])
```

## Full-screen terminal

The full-screen workspace uses a retro deep-blue canvas, bright green panel labels,
and a matching blue three-line command area. Three bordered panels show supported,
uncertain, and unsupported claim counts (dashes before the first check).
The transcript fills the main panel; terminals at least 100 columns wide also
show the loaded policy and session details. The sidebar hides on narrow terminals.
Grounded's logo and `? for help` hint remain visible. JSON and one-shot modes
are unchanged.

The design adapts the design-taste skill's hierarchy, equal edges, restrained
accents, and plain copy to a terminal. Its website assets and browser gates do not
apply to this Python UI. Layout checks cover 48x20, 100x32, and 160x45 terminals.

Install the UI dependency once, then launch:

```sh
python -m pip install -r requirements.txt
python checker.py
```

Inside the workspace:

```text
/demo
/reference examples/policy.txt
/answer examples/answer.txt
/save results.json
/quit
```

Or use `/policy`, submit pasted policy text, then submit an answer. Enter submits,
Alt+Enter inserts a line, Tab completes slash commands, Ctrl+P opens command completion,
PageUp/PageDown scroll the review, Ctrl+C clears the composer, and Ctrl+D exits.
Mouse scrolling is supported. `/new` clears the workspace and loaded policy. `/clear` (or Ctrl+L) clears the visible transcript and restores the welcome screen while keeping the loaded policy. `/welcome` replays the welcome message, `/history` lists
session commands, and `/theme` switches between dark and light colors. Up/Down
recall previous commands. Session history is kept in memory and is not saved to disk. Paths may contain spaces.
Saving refuses to overwrite existing files. `/help` lists all commands.

`--no-color` or `NO_COLOR` disables the theme. Without the optional dependency,
the CLI falls back to the basic scrolling interface; `--plain` selects it directly.
In plain mode, `/check` accepts multiple lines terminated by `.end`.

One-shot commands use readable output in a terminal and JSON when redirected:

```sh
python checker.py --demo --format pretty
python checker.py --demo --format json
python checker.py --plain
```

Interactive mode requires a real terminal. The core checking logic and JSON
schema are shared by every interface. Terminal controls are stripped from displayed
input, while JSON preserves original source text.

Each claim has its original text, a verdict, a verbatim reference excerpt (or
`null`), and a reason. JSON output also includes counts per verdict. CLI exit code
0 means the check ran successfully, even if claims are unsupported; invalid or
unreadable input returns 2 with an error on stderr.

## How it works

1. Split both inputs on sentence endings followed by whitespace, newlines, and
   semicolons. Strip leading list markers. A compound sentence stays one claim.
2. Compare complete token sequences after lowercasing, normalizing apostrophes
   and negative contractions, and ignoring most punctuation. Preserve word order,
   repetition, numbers, and currency/percentage symbols.
3. An exact normalized match to a complete reference sentence is `supported`.
   Questions cannot establish support.
4. Otherwise retrieve the closest sentence using multiset Dice word overlap,
   excluding a small grammatical stop-word list. Overlap of at least 0.45 is
   `uncertain`; lower overlap is `unsupported`. Questions are `uncertain`.

The threshold is an illustrative, uncalibrated heuristic. Retrieval overlap is
not a confidence score or a proof of entailment. Stop words are removed only for
retrieval, never for the support decision. Ties select the earliest sentence.

`unsupported` means this baseline found no sufficiently related evidence; it does
not mean the claim is false. `uncertain` means a human needs to compare the quoted
evidence. Changed quantities and negation deliberately remain uncertain rather
than being labeled contradictions by an unreliable heuristic.

## Original examples

All cases use a fictional policy: unopened items can be returned within 30 days
of delivery, and refunds go to the original payment method. The executable cases
and expected per-claim verdicts are in [examples/cases.json](examples/cases.json).

- **Supported:** restates both policy sentences; both claims are supported.
- **Unsupported:** invents free worldwide express shipping; no evidence found.
- **In between:** correctly states the refund method, drops the restrictions on
  returns, then invents free shipping. Returns one supported, one uncertain, and
  one unsupported claim, so the supported part does not hide the additions.

## Checks and tradeoffs

Tests cover the three cases, source excerpts, changed deadlines, negation,
dropped conditions, invented clauses, swapped subjects, repeated words,
normalization, questions, empty inputs, and the CLI success/error paths.

I chose a conservative matching baseline to make its decisions inspectable in
a take-home scope. It intentionally misses valid paraphrases: “Repayments take
five days” may not match “Refunds take 5 days.” Even reordered wording goes to
review. Generic shared words can also retrieve an irrelevant excerpt.

The splitter is approximate: abbreviations, headings, conjunctions, tables, and
cross-sentence pronouns are not understood. More seriously, context can invalidate
an exact sentence match: a preceding heading such as “For premium customers only”
is lost. Conflicting policy sentences and punctuation with semantic meaning are
also not resolved. This is a review aid, not an automated approval gate.

**One thing I would change:** keep each sentence attached to its section and
conditions, then evaluate a local entailment model on labeled paraphrase,
negation, quantity, and condition examples. Keep an abstention option and measure
false support before widening what counts as supported.

Built with Codex. Scope: the required function/CLI, three original cases, and
automated tests. Required-fact omission detection and semantic contradiction
classification are left out; the checker can flag a dropped condition for review
but cannot reliably infer which facts an answer must include.

## CLI conventions

The interface also follows [Better CLI](https://bettercli.org/): example-led help,
recoverable errors, minimal one-shot output, and separate human and script modes.

- `python checker.py --help` includes quick-start examples, environment settings,
  exit codes, and the documentation link. `--version` prints the version.
- In the full-screen session, `/help` groups commands by task; `/help reference`
  explains a specific command. Completion suggestions include descriptions.
- Misspelled slash commands suggest a correction without executing it.
- Missing, inaccessible, and existing output files explain how to recover.
- Redirected output defaults to JSON with no banners. Errors go to stderr.
  Interactive mode requires terminal input and output.
- `--no-color` and `NO_COLOR` disable the theme. One-shot/plain output also avoids
  colors when `TERM=dumb` is set. Verdict names carry meaning without color.
- Exit status 0 means the check completed, 2 means a usage/input error, and 130
  means Ctrl+C interrupted the process. Uncertain/unsupported verdicts remain
  report data, not execution failures.
