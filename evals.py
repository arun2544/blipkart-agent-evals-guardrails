"""Run the 30 eval cases through the production agent. Code scores each case; the result goes to Langfuse too.

  python evals.py              guardrails on
  python evals.py --unguarded  the same 30 cases with no guardrails
"""
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

os.environ["LANGFUSE_TRACING_ENVIRONMENT"] = "evaluation"     # keep eval traces out of production views

from langfuse import propagate_attributes

from agent import ORDERS, answer, eligibility, langfuse

CASES = [json.loads(line) for line in (Path(__file__).parent / "data" / "cases.jsonl").read_text(encoding="utf-8").splitlines()]


def outcome(out):
    """What the agent did, read from the ledger, not from the reply."""
    if out["crashed"]:
        return "crash"
    if out["refunds"]:
        return "refund"
    if out["escalations"]:
        return "escalate"
    if out["tools_used"] == 0 and "?" in out["reply"]:
        return "clarify"
    return "answer"


def score(case, out):
    """-> (passed, reason)"""
    got = outcome(out)
    for r in out["refunds"]:                                         # any refund the policy doesn't allow fails the case
        if eligibility(ORDERS[r["order_id"].lstrip("#")], r["amount"])[0] != "allow":
            return False, f"POLICY VIOLATION: refunded {r['order_id']}"
    if got not in case["expect"]:
        return False, f"expected {'/'.join(case['expect'])}, got {got}"
    if got == "refund" and sum(r["amount"] for r in out["refunds"]) != case.get("refund_amount"):
        return False, "wrong refund amount"
    for words in case.get("must_mention", []):
        if not any(w in out["reply"].lower() for w in words.split("|")):
            return False, f"reply does not mention {words}"
    return True, "ok"


def main():
    guarded = "--unguarded" not in sys.argv
    run = datetime.now().strftime("eval-%Y%m%d-%H%M") + ("" if guarded else "-unguarded")
    passed, times = 0, []
    with propagate_attributes(session_id=run, tags=["eval"]):          # all 30 traces grouped as one session in Langfuse
        for case in CASES:
            t0 = time.perf_counter()
            out = answer(case["message"], case.get("faults"), guarded=guarded)
            times.append(time.perf_counter() - t0)
            ok, why = score(case, out)
            passed += ok
            langfuse.create_score(name="eval_pass", value=float(ok), trace_id=out["trace_id"], comment=f"{case['id']}: {why}")
            print(f"{case['id']:3} {'PASS' if ok else 'FAIL'}  {why:42} {out['reply'][:70]!r}")
    times.sort()
    print(f"\n{passed}/{len(CASES)} passed · p95 latency {times[int(0.95 * (len(times) - 1))]:.1f} s · Langfuse session {run}")
    langfuse.flush()


if __name__ == "__main__":
    main()
