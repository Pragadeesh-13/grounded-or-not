# Grounded or not

A small, deterministic checker for a support answer against a reference policy.
Python 3.10+; standard library only. No API keys, model downloads, or installation.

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

## Interactive terminal

Start a persistent session with a welcome screen, colored verdicts, wrapped
claim text, and evidence panels:

```sh
python checker.py
```

Inside the session:

```text
/reference examples/policy.txt
/answer examples/answer.txt
/check
Refunds go to the original payment method.
.end
/save results.json
/quit
```

`/check` accepts multiple lines; finish with `.end` on its own line. `/demo`
runs the examples and `/help` lists commands. Paths can contain spaces. A loaded
reference stays available for repeated checks. Ctrl+C cancels an entry; Ctrl+D
(or the platform EOF shortcut) exits. Saving refuses to overwrite existing files.

One-shot commands automatically use readable output in a terminal and JSON when
redirected. Choose explicitly when needed:

```sh
python checker.py --demo --format pretty
python checker.py --demo --format json
python checker.py --demo --format pretty --no-color
```

`NO_COLOR` also disables color. Interactive mode needs a real terminal; use file
arguments or `--demo` in scripts. The interface uses only the standard library.
Terminal output strips control characters from supplied text. The checker and
JSON evidence preserve the original content.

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
