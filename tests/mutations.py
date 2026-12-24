"""A syntactic error, crash, or missing prover must never count as a rejection."""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

# Each pair changes the implementation only, keeping its contracts intact.
FAULTS = {
    "wrong_wide_reason": ("return INVALID;", "return LOCAL;", "invalid_wide"),
    "ignore_amount_limit": ("amount == 0 || amount > limit", "amount == 0", "payment_review"),
    "automatic_payment": ("amount > limit { return 0; }",
                          "amount > limit { return 1; }", "never_pay"),
    "reject_exact_limit": ("amount == 0 || amount > limit",
                           "amount == 0 || amount >= limit", "payment_review"),
    "oversized_allow": ("label > 255 || count > 255 {\n        return 0;",
                        "label > 255 || count > 255 {\n        return 1;", "oversized"),
    "revive_overflow": ("if total > 255 { 0 }", "if total > 255 { 1 }", "invalid_total"),
    "unknown_as_private": ("right > 255 { return SECRET; }",
                           "right > 255 { return PRIVATE; }", "protect_unknown"),
    "ignore_wide_veto": ("right > 255 { return 0; }", "right > 255 { return 2; }", "wide_veto"),
    "omit_second_count": ("agentguard_add_count(a_count, b_count)",
                          "agentguard_add_count(a_count, 1)", "parts_allow"),
    "inspect_write": ("if action != 1 { return 0; }",
                      "if action != 1 { return 1; }", "inspect_only"),
    "silent_overwrite": ("agentguard_merge(decision, 2)", "decision", "no_silent_replace"),
    "wrong_audit_reason": ("        PRIVATE_SEND\n", "        BULK_REMOTE\n", "private_send_reason"),
    "mass_deletion": ("{ BULK_DELETE }", "{ LOCAL }", "no_bulk_delete"),
    "secret_leak": ("        SENSITIVE\n", "        REVIEW_SEND\n", "no_secrets"),
    "silent_payment": ("        REVIEW_PAYMENT\n", "        LOCAL\n", "review_payment"),
    "implicit_approval": ("rule <= REVIEW_PAYMENT {\n        2", "rule <= REVIEW_PAYMENT {\n        1", "ask"),
    "downgrade": ("        PRIVATE\n", "        PUBLIC\n", "no_downgrade"),
    "ignore_veto": ("right > 2 {\n        0", "right > 2 {\n        1", "veto"),
}

source = Path("src/policy.rt").read_text(encoding="utf-8")
for name, (good, bad, obligation) in FAULTS.items():
    if source.count(good) != 1:
        raise SystemExit(f"Update mutation {name} to match exactly one implementation site")
    with tempfile.TemporaryDirectory(dir="build") as temp:
        mutant = Path(temp, "mutant.rt")
        mutant.write_text(source.replace(good, bad), encoding="utf-8")
        output = Path(temp, "mutant.dylib")
        result = subprocess.run([*sys.argv[1:], "--work", temp, mutant, output],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, timeout=180)
        # Early returns include a branch label between returns and clause.
        if (result.returncode != 1 or output.exists()
                or not re.search(rf"goal returns(?:-[a-zA-Z0-9_-]+)?-clause-{obligation},", result.stdout)
                or "theorem failed with exit code 1" not in result.stdout):
            print(result.stdout)
            raise SystemExit(f"Expected contract rejection for {name}")
        print(f"Rejected {name} by {obligation}")
