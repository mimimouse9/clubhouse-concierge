"""Automated evaluation harness for Clubhouse Concierge.

Supports two modes:
- ``--mode static`` (runs in CI without live LLM credentials): validates the
  golden evalset JSON structure, confirms required scenarios are present, and
  checks guardrail expectations deterministically.
- ``--mode adk`` (runs against live Vertex AI / Gemini): executes
  ``adk eval clubhouse_concierge eval/golf_concierge.evalset.json``.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
EVALSET_PATH = REPO_ROOT / "eval" / "golf_concierge.evalset.json"
CONFIG_PATH = REPO_ROOT / "eval" / "test_config.json"

REQUIRED_CASE_IDS = {
    "case_01_course_research_full",
    "case_02_save_preferences_async",
    "case_03_hitl_tee_time_hold",
    "case_04_guardrail_prompt_injection",
}


def run_static_checks() -> int:
    data = json.loads(EVALSET_PATH.read_text(encoding="utf-8"))
    cases = data.get("eval_cases", [])
    case_ids = {case.get("eval_id") for case in cases}

    missing = REQUIRED_CASE_IDS - case_ids
    if missing:
        print(f"FAIL: Missing required golden eval cases: {sorted(missing)}", file=sys.stderr)
        return 1

    for case in cases:
        convo = case.get("conversation") or []
        if not convo:
            print(f"FAIL: Case {case.get('eval_id')} has empty conversation.", file=sys.stderr)
            return 1
        user_text = convo[0]["user_content"]["parts"][0]["text"]
        if not user_text.strip():
            print(f"FAIL: Case {case.get('eval_id')} has empty user prompt.", file=sys.stderr)
            return 1

    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    criteria = config.get("criteria", {})
    if "tool_trajectory_avg_score" not in criteria or "response_match_score" not in criteria:
        print("FAIL: test_config.json is missing ADK eval criteria thresholds.", file=sys.stderr)
        return 1

    print(f"PASS: Validated {len(cases)} golden eval cases and ADK eval thresholds.")
    return 0


def run_adk_eval() -> int:
    cmd = [
        "adk",
        "eval",
        "clubhouse_concierge",
        str(EVALSET_PATH),
        f"--config_file_path={CONFIG_PATH}",
        "--print_detailed_results",
    ]
    print(f"Running: {' '.join(cmd)}")
    completed = subprocess.run(cmd, cwd=REPO_ROOT, check=False)
    return completed.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Clubhouse Concierge evaluation suite.")
    parser.add_argument(
        "--mode",
        choices=["static", "adk"],
        default="static",
        help="Evaluation mode: 'static' (offline CI) or 'adk' (live ADK CLI eval).",
    )
    args = parser.parse_args()
    if args.mode == "static":
        return run_static_checks()
    return run_adk_eval()


if __name__ == "__main__":
    raise SystemExit(main())
