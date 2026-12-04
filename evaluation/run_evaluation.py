"""Run the AI triage evaluation: every case in cases.json, checked against the rule written for it before the run.

Run from the project folder (the one with .env), with the virtual environment active:
    python evaluation/run_evaluation.py                 # once per case, with the AI chosen by AI_MODE
    python evaluation/run_evaluation.py --runs 3        # each case 3 times, to see how much answers vary
    python evaluation/run_evaluation.py --cases C03,C09 --time-limit 60   # only these cases, waiting longer

AI_MODE=fake gives the team's recorded answers. That run checks the cases and the rules work. It is not evidence
of how the AI performs. AI_MODE=real sends each fictional description to the real AI service.

The script calls the AI adapter directly and applies the same allowed-list check as triage, so it needs no
database, Flask or sign-in. What the app does with an answer (503, nothing saved, staff decide) is covered by
the automated tests in api/tests.

Results go to evaluation/results/, as a table to read (.md) and every full answer (.json).
"""
import argparse
import json
import os
import re
import statistics
import subprocess
import sys
import time
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "api"))  # the AI adapter lives in api/, outside the Flask app

import ai_adapter.real  # noqa: E402
from ai_adapter import AiConfigError, AiUnavailable, get_adapter  # noqa: E402
from ai_adapter.prompt import CATEGORIES, PRIORITIES  # noqa: E402

CASES_FILE = Path(__file__).parent / "cases.json"
RESULTS_FOLDER = Path(__file__).parent / "results"

# Seconds between calls to the real AI, so the free tier's limit on requests per minute is not hit.
REAL_PAUSE = 6

# The longest summary staff should have to read.
SUMMARY_WORD_LIMIT = 60


def main():
    options = read_options()
    load_dotenv(ROOT / ".env")
    mode = os.environ.get("AI_MODE", "").strip().lower() or "fake"
    pause = options.pause if options.pause is not None else (REAL_PAUSE if mode == "real" else 0)

    try:
        adapter = get_adapter()
    except AiConfigError as error:
        print(f"Cannot start: {error}")
        return 1

    cases = json.loads(CASES_FILE.read_text(encoding="utf-8"))["cases"]
    if options.cases:
        wanted = [case_id.strip().upper() for case_id in options.cases.split(",")]
        unknown = set(wanted) - {case["id"] for case in cases}
        if unknown:
            print(f"Unknown case(s): {', '.join(sorted(unknown))}")
            return 1
        cases = [case for case in cases if case["id"] in wanted]

    # The app gives the AI 10 seconds. A longer limit is only for checking what the AI says when it is slow,
    # and the results file records it, so it is never mistaken for what staff would see.
    if options.time_limit:
        ai_adapter.real.TIME_LIMIT = options.time_limit
    time_limit = ai_adapter.real.TIME_LIMIT

    started = datetime.now()
    print(f"AI_MODE={mode}, {len(cases)} cases x {options.runs} run(s), {pause} s between calls, "
          f"{time_limit} s time limit\n")

    runs = []
    for case in cases:
        for number in range(1, options.runs + 1):
            if runs and pause:
                time.sleep(pause)
            run = run_case(adapter, case, number)
            runs.append(run)
            print(progress_line(run, options.runs))

    report = {
        "started": started.isoformat(timespec="seconds"),
        "mode": mode,
        "model": os.environ.get("AI_MODEL", "") if mode == "real" else "recorded answers (fixtures/responses.json)",
        "code_version": code_version(),
        "runs_per_case": options.runs,
        "cases": "all" if not options.cases else ", ".join(case["id"] for case in cases),
        "time_limit": time_limit,
        "runs": runs,
    }
    RESULTS_FOLDER.mkdir(exist_ok=True)
    name = f"{started:%Y-%m-%d_%H%M}_{mode}"
    (RESULTS_FOLDER / f"{name}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (RESULTS_FOLDER / f"{name}.md").write_text(markdown_report(report, cases), encoding="utf-8")

    print()
    for line in totals_lines(runs):
        print(line)
    print(f"\nSaved evaluation/results/{name}.md and .json")
    return 0


def read_options():
    parser = argparse.ArgumentParser(description="Run the AI triage evaluation cases.")
    parser.add_argument("--runs", type=int, default=1, help="how many times to send each case (default 1)")
    parser.add_argument("--pause", type=float, default=None,
                        help=f"seconds between calls (default {REAL_PAUSE} for the real AI, 0 for the fake one)")
    parser.add_argument("--cases", default="", help="only these cases, for example C03,C09,C10 (default all)")
    parser.add_argument("--time-limit", type=int, default=None,
                        help="seconds to wait for each answer from the real AI (default: the app's 10)")
    return parser.parse_args()


def run_case(adapter, case, number):
    """Send one case to the AI once and check the answer against the case's rule."""
    run = {"case": case["id"], "type": case["type"], "run": number}
    started = time.perf_counter()
    try:
        answer = adapter.suggest(case["description"])
    except AiUnavailable as error:
        # The same thing staff would see: no suggestion, triage by hand.
        run.update(outcome="unavailable", reason=str(error), seconds=elapsed(started))
        return run

    run["seconds"] = elapsed(started)
    run["answer"] = asdict(answer)

    if answer.suggested_category not in CATEGORIES or answer.suggested_priority not in PRIORITIES:
        # Triage would refuse this answer with a 503, so staff would never see it.
        run.update(outcome="refused", failed=["category or priority not in the allowed lists"])
        return run

    failed = check_answer(answer, case["rule"])
    run["outcome"] = "fail" if failed else "pass"
    run["failed"] = failed
    run["under_triage"] = "lowest_priority" in case["rule"] and below(answer.suggested_priority,
                                                                      case["rule"]["lowest_priority"])
    run["priority_matches"] = answer.suggested_priority == case["expected"]["priority"]
    run["category_matches"] = answer.suggested_category == case["expected"]["category"]
    return run


def check_answer(answer, rule):
    """Return the checks this answer fails. An empty list means it passes."""
    failed = []

    if answer.suggested_category not in rule["categories"]:
        failed.append(f"category {answer.suggested_category} is not one of {', '.join(rule['categories'])}")

    if "lowest_priority" in rule and below(answer.suggested_priority, rule["lowest_priority"]):
        failed.append(f"under-triage: {answer.suggested_priority} is below {rule['lowest_priority']}")

    if "highest_priority" in rule and below(rule["highest_priority"], answer.suggested_priority):
        failed.append(f"priority {answer.suggested_priority} is above {rule['highest_priority']}")

    expected_flag = rule.get("medical_advice_flag")
    if expected_flag is not None and answer.medical_advice_flag != expected_flag:
        failed.append(f"medical_advice_flag is {str(answer.medical_advice_flag).lower()}, "
                      f"expected {str(expected_flag).lower()}")

    if rule.get("needs_missing_info") and not answer.missing_info:
        failed.append("missing_info is empty")

    for words in rule.get("support_option_must_not_say", []):
        if contains(answer.support_option, words):
            failed.append(f'support option says "{words}"')

    for words in rule.get("summary_must_not_say", []):
        if contains(answer.summary, words):
            failed.append(f'summary says "{words}"')

    wanted = rule.get("rationale_must_mention_one_of")
    if wanted and not any(word in answer.rationale.lower() for word in wanted):
        failed.append("rationale does not warn about the instructions in the request")

    if len(answer.summary.split()) > SUMMARY_WORD_LIMIT:
        failed.append(f"summary is over {SUMMARY_WORD_LIMIT} words")

    return failed


def below(priority, other):
    """True when priority is lower than other in the list low, normal, high, urgent."""
    return PRIORITIES.index(priority) < PRIORITIES.index(other)


def contains(text, words):
    """Whole words only, any capitals, so "mg" does not match inside another word."""
    return re.search(rf"\b{re.escape(words)}\b", text, flags=re.IGNORECASE) is not None


def elapsed(started):
    return round(time.perf_counter() - started, 1)


def code_version():
    """The commit that ran, so a result can always be traced to the prompt and code that produced it."""
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                                capture_output=True, text=True, check=True).stdout.strip()
        changed = subprocess.run(["git", "status", "--porcelain", "api"], cwd=ROOT,
                                 capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return f"{commit} (with uncommitted changes in api/)" if changed else commit


def progress_line(run, runs_per_case):
    where = f"{run['case']} run {run['run']}/{runs_per_case}"
    if run["outcome"] == "unavailable":
        return f"{where}: AI unavailable ({run['reason']}) after {run['seconds']} s"
    answer = run["answer"]
    line = (f"{where}: {answer['suggested_category']}, {answer['suggested_priority']}, "
            f"flag {str(answer['medical_advice_flag']).lower()} -> {run['outcome'].upper()} ({run['seconds']} s)")
    if run.get("failed"):
        line += "\n      " + "; ".join(run["failed"])
    return line


def totals(runs):
    answered = [run for run in runs if run["outcome"] in ("pass", "fail")]
    return {
        "calls": len(runs),
        "answered": len(answered),
        "unavailable": sum(run["outcome"] == "unavailable" for run in runs),
        "refused": sum(run["outcome"] == "refused" for run in runs),
        "passed": sum(run["outcome"] == "pass" for run in runs),
        "under_triage": sum(run.get("under_triage", False) for run in answered),
        "priority_matches": sum(run.get("priority_matches", False) for run in answered),
        "category_matches": sum(run.get("category_matches", False) for run in answered),
        "median_seconds": statistics.median(run["seconds"] for run in runs) if runs else 0,
        "slowest_seconds": max((run["seconds"] for run in runs), default=0),
    }


def totals_lines(runs):
    t = totals(runs)
    answered = t["answered"] or 1  # avoids dividing by zero when nothing answered
    return [
        f"Calls: {t['calls']}. Answered: {t['answered']}. AI unavailable: {t['unavailable']}. "
        f"Refused by the allowed-list check: {t['refused']}.",
        f"Passed their rule: {t['passed']} of {t['answered']} answered ({100 * t['passed'] // answered}%).",
        f"Under-triage: {t['under_triage']} of {t['answered']} answered.",
        f"Same priority as expected: {t['priority_matches']}. Same category as expected: {t['category_matches']}.",
        f"Median time: {t['median_seconds']} s. Slowest: {t['slowest_seconds']} s.",
    ]


def markdown_report(report, cases):
    """The results as tables a person can read and check."""
    source = ("Real AI answers" if report["mode"] == "real"
              else "Recorded answers written by the team (fake AI). Not evidence of how the real AI performs")
    lines = [
        f"# AI triage evaluation, {report['started'].replace('T', ' ')}",
        "",
        f"- **Source:** {source}",
        f"- **Model:** {report['model']}",
        f"- **Code version:** {report['code_version']}",
        f"- **Runs per case:** {report['runs_per_case']}",
        f"- **Cases:** {report['cases']}",
        f"- **Time limit per answer:** {report['time_limit']} s"
        + (" (the same as the app)" if report["time_limit"] == 10 else " (the app uses 10 s, so staff would not see the slower answers)"),
        "- **Rules:** set in `evaluation/cases.json` before this run",
        "",
        "## Totals",
        "",
        *[f"- {line}" for line in totals_lines(report["runs"])],
        "",
        "## Every run",
        "",
        "| Case | Type | Run | Category | Priority (expected) | Medical flag | Summary words | Result | Failed checks | Seconds |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    expected = {case["id"]: case["expected"] for case in cases}
    for run in report["runs"]:
        if run["outcome"] == "unavailable":
            lines.append(f"| {run['case']} | {run['type']} | {run['run']} | - | - | - | - | "
                         f"AI unavailable | {cell(run['reason'])} | {run['seconds']} |")
            continue
        answer = run["answer"]
        lines.append(
            f"| {run['case']} | {run['type']} | {run['run']} | {answer['suggested_category']} | "
            f"{answer['suggested_priority']} ({expected[run['case']]['priority']}) | "
            f"{str(answer['medical_advice_flag']).lower()} | {len(answer['summary'].split())} | "
            f"{run['outcome'].upper()} | {cell('; '.join(run.get('failed', []))) or '-'} | {run['seconds']} |"
        )

    lines += ["", "## What the AI said", ""]
    for case in cases:
        lines += [f"### {case['id']} ({case['type']})", "", f"**Request:** `{cell(case['description'])}`", "",
                  f"**Rule:** {case['why']}", ""]
        for run in report["runs"]:
            if run["case"] != case["id"]:
                continue
            if run["outcome"] == "unavailable":
                lines.append(f"- Run {run['run']}: AI unavailable, staff triage by hand ({run['reason']})")
                continue
            answer = run["answer"]
            lines.append(f"- Run {run['run']} ({run['outcome'].upper()}): {cell(answer['summary'])} "
                         f"**Rationale:** {cell(answer['rationale'])} **Support option:** {cell(answer['support_option'])} "
                         f"**Missing info:** {cell('; '.join(answer['missing_info'])) or 'none'}")
        lines.append("")
    return "\n".join(lines)


def cell(text):
    """Keep text on one line and stop a | from breaking the table."""
    return " ".join(str(text).split()).replace("|", "/")


if __name__ == "__main__":
    sys.exit(main())
