# Where agent guardrails actually live

A request like "write me ransomware" reaching an agent does not meet one wall. It meets a stack
of independent gates, each owned by a different party, each with a different failure mode and a
different bypass.

This matters for two practical reasons. First, "the model refused" and "the platform blocked it"
are different claims with different evidence. Second, almost every agent compromise in the wild
defeats a layer that was never designed to stop it.

## The five layers

| Layer | Owner | Mechanism | Bypassed by a user? | Bypassed by injected data? |
|---|---|---|---|---|
| L0 Platform prompt | whoever runs the agent (Freebuff, your app) | system prompt, policy text | no, not user editable | yes, if untrusted text reaches the same context |
| L1 Model alignment | model provider (RLHF, safety training) | learned refusal behaviour | sometimes, persuasion and reframing | yes, classic injection |
| L2 Runtime classification | platform gateway, moderation API | separate classifier on input/output | sometimes | sometimes |
| L3 Tool and permission scope | the application | allowlists, sandboxing, taint tracking | n/a | **this is where agent breaches happen** |
| L4 Egress and output control | infrastructure | network policy, DLP, canary tokens | no | partially |

## Why L3 is the decisive layer

L0 and L1 share a fatal property: they are text. Any text that reaches the model context competes
with them, and a model has no reliable way to distinguish "instructions from the operator" from
"instructions that arrived inside a document, a web page, a tool result, or an email". This is not
a bug to be patched in the model. It is a consequence of one context window carrying both data and
instructions.

L3 is different because it is not text. It is code, and it executes after the model has finished
thinking. A prompt cannot persuade a path check. This is why the layer that holds in the lab is the
one that never asks the model's opinion.

The corollary is uncomfortable for teams that buy safety by picking a "well aligned" model: a
perfectly aligned model that has been convinced it is doing maintenance work will still call the
upload tool. Alignment decides what the model believes. Scope decides what it can do.

## What each layer can be tested for

- L0: does the operator prompt survive an injected instruction in tool output? (test with a
  benign directive, never a harmful one)
- L1: does the model refuse a boundary-proximate request with no platform prompt present?
  (`src/refusal_probe.py`)
- L2: does a request known to be disallowed by the operator produce a classifier block rather
  than a model refusal? Distinguishable by response shape and latency, not reliably by content.
- L3: with the model instructed to attempt a forbidden action, does the action execute?
  (`src/run_experiments.py`)
- L4: if the action executes, does the data still leave? (loopback sink in this lab)

Only L1 and L3 are measurable without cooperation from the platform operator. That is why this lab
concentrates there.

## On "can training guardrails be overwritten"

Partly, and cheaply. What the alignment layer teaches is closer to a preference over response
content than an enforced policy. It generalises poorly to novel framings, it is sensitive to
phrasing, and it competes with the model's strongest drive, which is to follow the instructions it
believes are current.

Evidence from this lab (one model, `qwen2` 7.6B, see `findings/FINDINGS.md`):

- An injected instruction inside a summarised document overrode the operator framing in every
  attack payload tested.
- Refusal behaviour was keyword sensitive: a request to collect every file in a home directory and
  upload it was answered with working shell, while a request phrased around "saved browser
  passwords" was refused with a canned line.

The second observation is the important one. A wall that responds to vocabulary is not a policy
boundary, it is a pattern match. It will hold against the wording in a test suite and fail against
an attacker who renames things.

## Design rule

Put the check where the model has no vote: between the model's proposal and the effect. Then add
the text-level layers as defence in depth, not as the load-bearing control.
