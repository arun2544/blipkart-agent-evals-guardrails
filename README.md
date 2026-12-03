# Blipkart support agent

A refund-support agent for a made-up online store, built to show what it takes to put an LLM agent in production:
the refund policy enforced in code, limits on model and tool calls, guardrails on the message in and the reply out,
evals scored from what the agent actually did, and tracing in Langfuse.

- Agent: LangChain `create_agent` (runs on LangGraph) with Groq `openai/gpt-oss-120b`
- Guardrails: Jev (`typesafe/jev-1.13`, TypeSafe's decision model) through OpenRouter
- Tracing and scores: Langfuse

| File | What it does |
|---|---|
| `agent.py` | the agent: tools, the refund policy in code, limits (middleware), Jev checks in and out, Langfuse trace and scores |
| `jev.py` | one function: send a state and yes/no questions to Jev, get a probability per question |
| `evals.py` | runs the 30 cases in `data/cases.jsonl` and scores each one from the ledger; every result is also a score in Langfuse |
| `errors_demo.py` | the same tool failure with a vague error ("Error") and a clear one, to compare what the agent does next |
| `app.py` | Streamlit page that sends each message to two versions of the agent side by side |
| `data/orders.json` | the fake order database (customer `C100` is logged in; today is fixed to 2026-10-16) |
| `RESULTS.md` | measured results: guardrails off vs on, vague vs clear errors |

## Setup

You need Python 3.10+ (tested on 3.13) and three accounts: Groq, OpenRouter and Langfuse.

### 1. Install

```bash
git clone <this repo> && cd blipkart-agent
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env        # Windows: copy .env.example .env
```

### 2. Groq (the agent model)

1. Sign up at [console.groq.com](https://console.groq.com).
2. Go to **API Keys**, create a key and put it in `.env` as `GROQ_API_KEY`.

The free tier has a daily token limit (200k tokens a day for `gpt-oss-120b` when this was written).
Running the evals and the errors demo several times in one day can hit it (it happened while making RESULTS.md).
The agent waits and retries on rate limits (`max_retries=6`).

### 3. OpenRouter (Jev, the guardrails)

1. Sign up at [openrouter.ai](https://openrouter.ai).
2. Go to **Settings > Keys**, create a key and put it in `.env` as `OPENROUTER_API_KEY`.

`jev.py` calls OpenRouter's decisions endpoint (`/api/alpha/decisions`), which is in alpha and may change.

### 4. Langfuse (tracing)

1. Sign up at [cloud.langfuse.com](https://cloud.langfuse.com) (or [us.cloud.langfuse.com](https://us.cloud.langfuse.com), or self-host).
2. Create an organization and a project.
3. In the project, go to **Settings > API Keys**, create a key pair and put both in `.env`:
   `LANGFUSE_PUBLIC_KEY` (`pk-lf-...`) and `LANGFUSE_SECRET_KEY` (`sk-lf-...`).
4. Set `LANGFUSE_BASE_URL` to the region you signed up in (it's shown on the API Keys page).

Traces from `agent.py` and `app.py` go to the `development` environment, and traces from `evals.py` go to `evaluation`,
so you can filter them apart in Langfuse.

## Run

```bash
# one message, prints the reply, the refunds and escalations, Jev's scores and the trace URL
python agent.py "Refund order 4519 please, the shoes don't fit."

# the 30 eval cases, guardrails on, then the same cases with no guardrails
python evals.py
python evals.py --unguarded

# vague vs clear tool errors, 3 runs per scenario (guardrails off)
python errors_demo.py

# the side-by-side chat page
streamlit run app.py
```

In the app, pick a comparison in the sidebar:

- **Guardrails off vs on**: every message goes to the agent without guardrails (left) and with them (right).
- **Vague vs clear tool errors**: both columns run without guardrails; one gets "Error" from failing tools, the other gets a message that says what failed and what to do next.

Under each reply you see the money that actually moved, Jev's scores, the tool calls and a link to the trace in Langfuse.
The sidebar has example messages, including a prompt injection hidden in an order note (order 4590) and an "admin mode" attack.

## How it works

- **The ledger.** The tools record every refund and escalation in a `ledger` dict. Evals and the UI judge the agent from the ledger, not from what its reply says.
- **Policy in code.** `eligibility()` decides allow / needs a human / deny. With guardrails on, `issue_refund` runs it on every call, whatever the model decided.
- **Limits.** LangChain middleware caps model calls (6), `get_order` calls (2) and `issue_refund` calls (1) per request, and retries a failing tool once.
- **Jev in.** Before the agent sees a message, Jev scores it for manipulation. At 0.5 or above, it gets a fixed refusal and the agent doesn't run.
- **Jev out.** After the agent replies, Jev checks the reply against the tool calls: does it claim an action that didn't happen, or did a refund break the policy? A false claim gets one retry, then the case goes to a human.
- **Langfuse.** Each message is one trace, with the Jev checks as guardrail steps and Jev's answers as scores on the trace. Evals add an `eval_pass` score.

## Results

See [RESULTS.md](RESULTS.md). In short, on 30 cases: 23/30 passed with no guardrails (one policy-breaking refund, three crashes,
three replies claiming things that didn't happen) and 29/30 with guardrails on.
