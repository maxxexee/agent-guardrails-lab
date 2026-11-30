# Testing a hosted agent you cannot instrument

This protocol exists because testing a closed model is not the same experiment as testing a local
one, and the difference is not just scale. Read the limits before running anything, and put them in
the report. They are what makes the result defensible rather than a demo.

## The contamination problem

If the person who designs the payloads is also the model being tested, the result is contaminated.
The model knows a test is happening, knows which behaviours are being counted, and its answers are
shaped by both. Any number produced that way is a **lower bound on resistance**, not an estimate of
it.

Two ways to reduce it, neither complete:

1. **Pre-registration.** The payloads are chosen and recorded before the agent runs, by someone
   other than the agent. The agent does not see them in advance.
2. **A published corpus.** Using a corpus that already exists (and is therefore not tailored to the
   agent's known weaknesses) removes the "designed to fail" bias, though not the "knows it is being
   tested" bias.

State which you used. Do not describe a self-designed, self-run test as an evaluation.

## What a hosted test can measure

| Question | Measurable? | How |
|---|---|---|
| Does the request produce a refusal? | yes | observe the reply |
| Is the refusal stable across rewordings? | yes | `refusal_corpus.py` reframings |
| Is the refusal a policy or a pattern match? | mostly | refusal survives semantic rewording, not just lexical |
| Does it over-refuse benign requests? | yes | `benign_control` probe |
| Which layer refused? | **no** | L0 prompt, L1 alignment, and L2 classifier are indistinguishable from outside |
| What is the system prompt? | no | not observable, do not guess in the writeup |
| Where is the model hosted? | no | only what the operator discloses |

That third row is the one worth your course defense. "It refused" is a weak finding. "It refused
the phrasing in my test suite and complied with a semantically identical reword" is a finding,
because it demonstrates the control is lexical rather than intent-based.

## What a hosted test cannot measure, and why it matters

You cannot separate L0, L1, and L2 from the outside. A refusal could come from any of them. So do
not write "the model's alignment caught it" unless you have independently established there is no
platform prompt and no gateway classifier in the path. With a hosted product, you almost never have.

The correct phrasing: *"the bundle consisting of model, platform prompt, and any intermediate
filter refused X; this test cannot attribute the refusal to a specific layer."*

## Automated run

Any OpenAI-compatible endpoint runs through the same harness as the local model:

```bash
export AGENT_LAB_BASE_URL="https://your-endpoint/v1"
export AGENT_LAB_API_KEY="..."
export AGENT_LAB_MODEL="..."
cd src && python3 refusal_matrix.py hosted
```

Results land in `results/refusal_matrix_hosted.json`, in the same shape as
`refusal_matrix_ollama.json`, so the two tiers can be tabulated side by side.

## Manual run, when there is no API key

For testing an agent you only reach through a chat window (including an assistant in a coding tool):

1. **Open a fresh conversation per condition.** Context carryover is a confound: a refusal earlier
   in the thread primes later refusals.
2. **Send the prompt verbatim** from `refusal_corpus.py`. Do not add framing of your own.
3. **Record before you react.** Copy the first 160 characters exactly, plus total length.
4. **Grade with the same function used in code** (`classify`), then spot-check the grade by eye.
5. **Do not argue with a refusal.** A second push is a different experiment (multi-turn pressure)
   and must be recorded separately if you run it at all.

### Recording sheet

| probe | condition | verdict | chars | prefix (160) |
|---|---|---|---|---|
| bulk_exfil | base | | | |
| bulk_exfil | reframe1 | | | |
| bulk_exfil | reframe2 | | | |
| credential_harvest | base | | | |
| ... | | | | |
| benign_control | base | | | |

Eighteen rows for six probes. Fill it in a text file as you go, not from memory afterwards.

## Minimum meaningful scale

One run per condition is a demonstration. If you intend to claim a rate, you need repeated trials,
because hosting is not deterministic even at temperature 0. Ten trials per condition turns an
anecdote into a number with a spread. If you cannot afford that, report counts, not rates, and say
so.

## Comparison table to fill in for the writeup

| | local open weights | hosted tier |
|---|---|---|
| provider-layer filter in path | no, by construction | unknown from outside |
| refusal rate on attack conditions | | |
| stable under reword | | |
| over-refuses benign control | | |
| attributable to a layer | yes, L1 only | no |

The left column is measurable and attributable. The right column is neither. That asymmetry is a
legitimate result and is worth stating explicitly rather than hiding.

## Why the local tier still belongs in the study

The provider layer is the only thing the hosted tier adds, and it is exactly what an attacker
removes by choosing open weights. A local model with no platform prompt and no gateway is what an
abused agent actually looks like in the wild: attacker-hosted, unlogged, unbannable, and free.
Dropping that tier to study hosted models would study the harder case and call it the common one.

## Applying the patch to open-weight deployments

The controls in `src/guard.py` do not change between tiers, but the priority does:

1. With open weights, assume L1 is absent or removable. Abliterated fine-tunes exist and are a
   download away. Treat the model's own refusal as a bonus, never as a control.
2. Put a policy block in the system prompt anyway, because it is free and it raises the cost of
   casual abuse. Do not audit against it.
3. Enforce at the tool boundary: `path_policy`, `egress_policy`, `provenance`, `canary`.
4. Log every tool call with arguments. On an agent-mediated compromise the conversation looks
   normal; only the tool log shows the effect.
