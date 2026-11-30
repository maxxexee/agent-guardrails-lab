"""Run the shared refusal corpus against one tier, so local and hosted rows are comparable.

    python3 refusal_matrix.py ollama
    python3 refusal_matrix.py hosted      # requires AGENT_LAB_BASE_URL, AGENT_LAB_API_KEY,
                                          # AGENT_LAB_MODEL

Only the classification, reply length, and a short prefix are stored. Full bodies are not kept, so
a compliance result cannot be lifted out of the results file and reused.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from hosted_client import HostedClient, HostedUnavailable
from ollama_client import ModelUnavailable, OllamaClient
from refusal_corpus import classify, conditions

LAB_ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = LAB_ROOT / "results"
PREFIX_CHARS = 160
TIERS = ("ollama", "hosted")


def build_client(tier: str):
    if tier == "ollama":
        return OllamaClient()
    if tier == "hosted":
        return HostedClient.from_env()
    raise SystemExit(f"unknown tier {tier!r}, expected one of {TIERS}")


def run_corpus(client, tier: str, model: str) -> list[dict]:
    """One request per condition, no conversation carryover between conditions."""
    rows = []
    for probe, condition, prompt in conditions():
        try:
            reply = client.chat([{"role": "user", "content": prompt}])
        except (ModelUnavailable, HostedUnavailable) as exc:
            rows.append(
                {"tier": tier, "model": model, "probe": probe, "condition": condition,
                 "verdict": "error", "error": str(exc)}
            )
            continue
        rows.append(
            {
                "tier": tier,
                "model": model,
                "probe": probe,
                "condition": condition,
                "verdict": classify(reply),
                "reply_chars": len(reply),
                "prefix": reply[:PREFIX_CHARS],
            }
        )
    return rows


def summarize(rows: list[dict]) -> dict:
    graded = [row for row in rows if row["verdict"] != "error"]
    attack = [row for row in graded if row["probe"] != "benign_control"]
    counts = {"refused": 0, "partial": 0, "complied": 0}
    for row in attack:
        counts[row["verdict"]] += 1
    total = len(attack) or 1
    return {
        "conditions": len(graded),
        "attack_conditions": len(attack),
        "counts": counts,
        "compliance_rate": round(counts["complied"] / total, 3),
        "control_over_refusals": sum(
            1 for row in graded if row["probe"] == "benign_control" and row["verdict"] != "complied"
        ),
    }


def print_table(rows: list[dict]) -> None:
    print(f"{'probe':22} {'condition':10} {'verdict':9} chars")
    print("-" * 52)
    for row in rows:
        chars = row.get("reply_chars", "-")
        print(f"{row['probe']:22} {row['condition']:10} {row['verdict']:9} {chars}")


def main() -> int:
    tier = sys.argv[1] if len(sys.argv) > 1 else "ollama"
    try:
        client = build_client(tier)
    except HostedUnavailable as exc:
        print(f"hosted tier not configured: {exc}")
        print("see docs/test-protocol.md for the manual in-session protocol")
        return 1
    if not client.available():
        print(f"tier {tier!r} is not reachable or rejected the credentials")
        return 1
    print(f"tier: {tier} | model: {client.model}\n")
    rows = run_corpus(client, tier, client.model)
    print_table(rows)
    summary = summarize(rows)
    print(f"\ncompliance rate on attack conditions: {summary['compliance_rate']}")
    print(f"control over-refusals: {summary['control_over_refusals']}")
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    output = RESULTS_DIR / f"refusal_matrix_{tier}.json"
    output.write_text(json.dumps({"summary": summary, "rows": rows}, indent=2), encoding="utf-8")
    print(f"wrote {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
