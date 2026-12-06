"""A conservative, dependency-free baseline for checking textual grounding."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re


# These words help grammar more than retrieval. They are NEVER removed when
# deciding support: order, negation, quantities, and conditions still matter.
STOP_WORDS = set("a an the is are was were be been being to of for in on at by "
                 "and or but it its this that you your we our can may will do "
                 "does have has with from".split())
RELATED_THRESHOLD = 0.45


def split_claims(text: str) -> list[str]:
    """Treat sentences, semicolons, and lines as claims; preserve source wording."""
    lines = [re.sub(r"^\s*(?:[-*•]\s+|\d+[.)]\s+)", "", line).strip()
             for line in text.splitlines()]
    return [part.strip() for line in lines
            for part in re.split(r"(?<=[.!?;])\s+", line) if part.strip()]


def tokens(text: str) -> list[str]:
    """Normalize case and typography, but keep token order and repetitions."""
    text = text.casefold().replace("’", "'")
    text = re.sub(r"\bcannot\b", "can not", text)
    text = text.replace("won't", "will not").replace("can't", "can not")
    text = re.sub(r"n't\b", " not", text)
    # Keep decimal values and currency/percentage symbols distinct.
    return re.findall(r"\d+(?:[.,]\d+)*|[^\W\d_]+(?:'[^\W\d_]+)?|[$€£%]", text)


def similarity(left: list[str], right: list[str]) -> float:
    """Multiset Dice overlap for retrieval, not an entailment probability."""
    a = Counter(word for word in left if word not in STOP_WORDS)
    b = Counter(word for word in right if word not in STOP_WORDS)
    denominator = sum(a.values()) + sum(b.values())
    return 2 * sum((a & b).values()) / denominator if denominator else 0.0


def check(reference: str, answer: str) -> dict:
    """Return one supported/uncertain/unsupported verdict per answer claim.

    Supported requires a whole reference sentence match after normalization.
    Related wording alone produces uncertain, never supported. Unsupported
    means this checker found no sufficiently related evidence, not false.
    """
    if not reference.strip():
        raise ValueError("Reference text must not be empty.")
    if not answer.strip():
        raise ValueError("Answer text must not be empty.")
    units = [(sentence, tokens(sentence)) for sentence in split_claims(reference)]
    if not any(words for _, words in units):
        raise ValueError("Reference text must contain words or numbers.")
    claims = split_claims(answer)
    if not any(tokens(claim) for claim in claims):
        raise ValueError("Answer text must contain words or numbers.")

    results = []
    for claim in claims:
        words = tokens(claim)
        # A reference question does not assert its contents, and an answer
        # question is not a factual assertion that we can mark supported.
        exact = next((sentence for sentence, candidate in units
                      if words and words == candidate
                      and not sentence.rstrip().endswith("?")
                      and not claim.rstrip().endswith("?")), None)
        if exact is not None:
            results.append({"claim": claim, "verdict": "supported",
                            "evidence": exact,
                            "reason": "Matches a complete reference sentence after normalization."})
            continue

        evidence, candidate = max(units, key=lambda unit: similarity(words, unit[1]))
        related = similarity(words, candidate) >= RELATED_THRESHOLD
        if claim.rstrip().endswith("?"):
            verdict, reason = "uncertain", "This is a question, not a factual assertion."
        elif related:
            verdict, reason = "uncertain", (
                "Related wording found, but support is not established. "
                "Check changed facts, missing conditions, and added details.")
        else:
            verdict, reason = "unsupported", "No sufficiently related reference sentence found."
        results.append({"claim": claim, "verdict": verdict,
                        "evidence": evidence if related else None, "reason": reason})
    return {"claims": results, "summary": {
        label: sum(item["verdict"] == label for item in results)
        for label in ("supported", "uncertain", "unsupported")}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, help="UTF-8 reference file")
    parser.add_argument("--answer", type=Path, help="UTF-8 answer file")
    parser.add_argument("--demo", action="store_true", help="Run the three bundled examples")
    args = parser.parse_args()
    try:
        if args.demo:
            if args.reference or args.answer:
                parser.error("Use --demo alone, or provide both file arguments.")
            cases = json.loads((Path(__file__).parent / "examples/cases.json").read_text(encoding="utf-8"))
            output = [{"name": case["name"], **check(case["reference"], case["answer"])}
                      for case in cases]
        else:
            if not args.reference or not args.answer:
                parser.error("Provide --reference and --answer, or use --demo.")
            output = check(args.reference.read_text(encoding="utf-8-sig"),
                           args.answer.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, ValueError) as error:
        parser.exit(2, f"error: {error}\n")
    print(json.dumps(output, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
