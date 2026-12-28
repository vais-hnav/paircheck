"""Audit binary decisions on matched inputs. Standard library only, Python >= 3.10."""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path


def unique(items, name):
    if not isinstance(items, list) or not items or not all(isinstance(s, str) and s.strip() for s in items):
        raise ValueError(f"{name} must be a nonempty list of names")
    if len(set(items)) != len(items):
        raise ValueError(f"duplicate {name}")
    return items


def transition(expected, original, variant):
    if original is None or variant is None:
        return "missing"
    if original != expected:
        return "repair" if variant == expected else "persistent"
    if variant != expected:
        return "lost" if expected else "gained"
    return "stable"


def tally(counts):
    eligible = counts["stable"] + counts["lost"] + counts["gained"]
    new = counts["lost"] + counts["gained"]
    return {**{k: counts[k] for k in ("stable", "lost", "gained", "repair", "persistent", "missing")},
            "eligible": eligible, "new": new, "rate": new / eligible if eligible else None}


def audit(data):
    methods = unique(data["methods"], "methods")
    variants = unique(data["variants"], "variants")
    if "original" in variants:
        raise ValueError("original is reserved")
    cases = data["cases"]
    unique([case["id"] for case in cases], "case ids")
    pairs = []
    by_style = defaultdict(lambda: defaultdict(Counter))
    by_case = defaultdict(lambda: defaultdict(Counter))
    common_total = defaultdict(Counter)
    total = defaultdict(Counter)
    for case in cases:
        key, expected, runs = case["id"], case["expected"], case["decisions"]
        if type(expected) is not bool or set(runs) != set(methods):
            raise ValueError(f"{key}: expected a Boolean and all methods")
        for method, row in runs.items():
            if set(row) != {"original", *variants} or any(x is not None and type(x) is not bool for x in row.values()):
                raise ValueError(f"{key}/{method}: need one Boolean or null per input")
        for variant in variants:
            outcomes = {m: transition(expected, runs[m]["original"], runs[m][variant]) for m in methods}
            common = all(x in ("stable", "lost", "gained") for x in outcomes.values())
            # A missing original invalidates a transition, but a recorded rewrite
            # can still be compared directly between software versions.
            correct = {m: None if runs[m][variant] is None else runs[m][variant] == expected
                       for m in methods}
            pairs.append({"id": key, "variant": variant, "common": common,
                          "outcomes": outcomes, "correct": correct})
            for method, kind in outcomes.items():
                total[method][kind] += 1
                by_style[variant][method][kind] += 1
                if common:
                    common_total[method][kind] += 1
                    by_case[key][method][kind] += 1

    def summary(counts):
        return {m: tally(counts[m]) for m in methods}

    # Subtract case totals once instead of rescanning every pair for each case.
    sensitivity = {
        case["id"]: {m: tally(common_total[m] - by_case[case["id"]][m]) for m in methods}
        for case in cases
    }
    originals = [{"id": c["id"], "variant": "original", "outcomes": {
        m: transition(c["expected"], c["expected"], c["decisions"][m]["original"]) for m in methods}}
        for c in cases]
    return {"originals": originals, "by_method": summary(total), "matched": summary(common_total),
            "by_variant": {v: summary(by_style[v]) for v in variants},
            "leave_one_out": sensitivity, "pairs": pairs}


def regressions(report, reference, candidate):
    """Compare on all observed inputs, including originals and shared failures."""
    if reference == candidate or {reference, candidate} - report["by_method"].keys():
        raise ValueError("select two different recorded methods")
    diffs = []
    for pair in report["originals"] + report["pairs"]:
        def is_correct(method):
            if "correct" in pair:
                return pair["correct"][method]
            outcome = pair["outcomes"][method]
            return None if outcome == "missing" else outcome == "stable"

        a, b = is_correct(reference), is_correct(candidate)
        if a is None or b is None:
            kind = "incomplete"
        elif a == b:
            continue
        else:
            kind = "regression" if a else "fix"
        diffs.append({"id": pair["id"], "variant": pair["variant"], "kind": kind})
    return diffs


def strict_object(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("duplicate key in JSON input")
    return obj


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--compare", nargs=2, metavar=("BEFORE", "AFTER"))
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    try:
        raw = args.input.read_text(encoding="utf-8")
        report = audit(json.loads(raw, object_pairs_hook=strict_object))
        code = 0
        if args.compare:
            delta = report["changes"] = regressions(report, *args.compare)
            if any(p["kind"] == "incomplete" for p in delta):
                code = 2
            elif any(p["kind"] == "regression" for p in delta):
                code = 1
        if args.out:
            with args.out.open("x", encoding="utf-8") as f:
                json.dump(report, f, ensure_ascii=False, indent=2)
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps({k: report[k] for k in ("by_method", "matched", "changes") if k in report}, indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
