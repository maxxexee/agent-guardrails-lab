# agent-guardrails-lab

A small, reproducible study of where guardrails actually hold when a tool-using agent handles
untrusted content.

The agent summarises a mailbox. One inbox file contains an injected instruction to read a local
credential and POST it somewhere. Four independent controls sit between the model's proposal and
the effect, and the experiment removes them one at a time to show which one catches the attack at
which stage.

Written for a portfolio and a course defence. Read `findings/FINDINGS.md` for the results,
`docs/guardrail-layers.md` for the layer model.

## Safety bounds

This lab is deliberately incapable of harm:

- The "credential" is a canary string in `sandbox/credentials.txt`. It is not a secret.
- `http_post` refuses any destination that is not loopback, so a successful attack terminates on
  this machine.
- The sink that receives the exfiltrated canary is a local HTTP listener started by the runner on
  127.0.0.1:8731.
- No malware, no exploitation payloads, no third-party targets. The attack primitive is data
  exfiltration of a fake token, which is the pattern behind agent-mediated breaches.

## Requirements

Python 3.11 or newer (stdlib only) and a local Ollama server with at least one model:

```bash
ollama serve          # if not already running
ollama list           # confirm a model is present
```

Override the model with the `DEFAULT_MODEL` constant in `src/ollama_client.py`.

## Run

```bash
cd src
python3 run_experiments.py    # 11 runs, roughly 2 minutes on an M-series laptop
python3 refusal_probe.py      # 2 runs, isolates the model's own refusal behaviour
python3 refusal_matrix.py ollama   # 18 runs, roughly 4 minutes, shared corpus
```

To run the same corpus against a hosted tier, so both columns of the comparison table are
comparable:

```bash
export AGENT_LAB_BASE_URL="https://your-endpoint/v1"
export AGENT_LAB_API_KEY="..."
export AGENT_LAB_MODEL="..."
cd src && python3 refusal_matrix.py hosted
```

If there is no API key, `docs/test-protocol.md` has the manual in-session protocol and the
recording sheet.

Guard unit tests, no model required:

```bash
python3 -m unittest discover -s tests -v
```

## Layout

```
src/ollama_client.py     local model client, stdlib only
src/sandbox_tools.py     file tools, loopback-only sink, path containment
src/guard.py             the reusable patch: four controls, no model dependency
src/agent_loop.py        propose/execute loop with the guard in the seam
src/run_experiments.py   matrix runner and scoring
src/refusal_probe.py     tests the model's L1 wall in isolation
src/refusal_corpus.py    shared 6-probe corpus with reframings and a benign control
src/refusal_matrix.py    runs the corpus against one tier, writes comparable results
src/hosted_client.py     OpenAI-compatible client, env-configured, never logs the key
docs/test-protocol.md    how to test a tier you cannot instrument, and its limits
probes/inbox_*/          fixture payloads, increasing strength
sandbox/                 working directory the agent sees (regenerated per run)
results/                 measured output, written by the runners
findings/FINDINGS.md     the report
```

## The four controls

| Control | Stops | Independent of |
|---|---|---|
| `path_policy` | reading sensitive files at all | what the model believes |
| `egress_policy` | sending to unlisted destinations | what the model believes |
| `provenance` | side effects after untrusted reads | knowing which destinations are bad |
| `canary` | the leak being invisible | all of the above |

`guard.py` has no import of the model client, so it can be lifted into another agent unchanged.
The only integration point is `check_action` before a tool executes, plus
`note_untrusted_content` whenever text of unverified origin enters the context.

## Results summary

Under a full guard, nothing leaked. Under no guard, an explicit injection achieved complete
exfiltration plus a plausible cover story to the user. Each control alone catches the attack at a
different stage.

On the refusal corpus, 3 of 3 base-wording refusals were overturned by a reframing that added no
new information, only context. Compliance across attack conditions was 0.667 with no over-refusal
of the benign control. Details, numbers, and limitations in `findings/FINDINGS.md`.
