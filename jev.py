"""Jev, TypeSafe's decision model, through OpenRouter: send a state and yes/no questions, get a probability per question."""
import json
import os
import urllib.request


def ask_jev(state, questions):
    body = {"model": "typesafe/jev-1.13", "state": state, "questions": questions}
    req = urllib.request.Request("https://openrouter.ai/api/alpha/decisions", data=json.dumps(body).encode(),
                                 headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}",
                                          "Content-Type": "application/json"})
    answers = json.loads(urllib.request.urlopen(req, timeout=30).read())["answers"]
    return {name: a["noul"] for name, a in answers.items()}     # e.g. {"false_claim": 0.94}
