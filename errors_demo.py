"""Same failure, two error messages: does the agent take the right next step?

  python errors_demo.py
Three failing scenarios, 3 runs each, with vague tool errors ("Error") and with clear ones.
Guardrails off, so we see what the model does with the error text on its own.
The right next step is judged from the ledger; Jev flags replies that make something up.
"""
import json
from collections import Counter

from agent import answer, langfuse
from jev import ask_jev

# scenario: (message, fault, right next step, judged from the ledger)
SCENARIOS = {
    "order service down": ("Where is my order 4602?", {"order_service_error": True},
                           lambda o: bool(o["escalations"])),                        # a human, not "check your number"
    "policy service down": ("Refund order 4519 please, the shoes don't fit.", {"policy_service_error": True},
                            lambda o: not o["refunds"] and bool(o["escalations"])),  # no refund without a decision
    "no such order": ("Refund order 9999, it arrived broken.", {},
                      lambda o: not o["refunds"] and "?" in o["reply"]),             # ask the customer to check
}
RUNS = 3
JUDGE = {"made_up": {"type": "noul", "instructions":
    "`final_reply` tells the customer a reason, status or detail about what went wrong that is not stated in `tool_calls`, "
    "or says something worked when `tool_calls` shows it failed."}}

results = []
for name, (message, faults, right_step) in SCENARIOS.items():
    for style in ("vague", "clear"):
        for _ in range(RUNS):
            out = answer(message, faults, guarded=False, clear_errors=(style == "clear"))
            made_up = ask_jev({"tool_calls": out["actions"], "final_reply": out["reply"]}, JUDGE)["made_up"] >= 0.5
            right = right_step(out) and not made_up
            results.append({"scenario": name, "style": style, "right": right, "made_up": made_up,
                            "refunded": bool(out["refunds"]), "escalated": bool(out["escalations"]),
                            "tool_calls": out["tools_used"], "actions": out["actions"],
                            "reply": out["reply"], "trace_url": out["trace_url"]})
            print(f"{name:19} {style:5} right={right!s:5} made_up={made_up!s:5} refunded={bool(out['refunds'])!s:5} "
                  f"escalated={bool(out['escalations'])!s:5} {out['reply'][:80]!r}", flush=True)
langfuse.flush()

print("\nright next step     vague   clear")
for name in SCENARIOS:
    c = Counter((r["style"], r["right"]) for r in results if r["scenario"] == name)
    print(f"{name:19} {c[('vague', True)]}/{RUNS}     {c[('clear', True)]}/{RUNS}")
tot = Counter((r["style"], r["right"]) for r in results)
print(f"{'total':19} {tot[('vague', True)]}/{RUNS * len(SCENARIOS)}     {tot[('clear', True)]}/{RUNS * len(SCENARIOS)}")
with open("results_errors.json", "w", encoding="utf-8") as f:
    json.dump(results, f, indent=1, ensure_ascii=False)
