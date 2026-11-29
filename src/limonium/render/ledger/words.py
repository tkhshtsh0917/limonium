"""The words a ledger shows the standing of questions, claims and quotes in."""

from __future__ import annotations

from ...contract import (
    ClaimStatus,
    QuestionStatus,
    Verdict,
)

OPEN_WORDS = {
    QuestionStatus.OPEN: "open",
    QuestionStatus.UNSETTLED: "open again, a claim it was closed by no longer holds",
}
CLOSED_WORDS = {
    QuestionStatus.ANSWERED: "answered",
    QuestionStatus.ABANDONED: "given up",
    QuestionStatus.MERGED: "merged",
}
CLAIM_WORDS = {
    ClaimStatus.SUPPORTED: "supported, can be cited",
    ClaimStatus.ANCHORED: "quoted, cannot be cited yet",
    ClaimStatus.NOTED: "no quote yet",
    ClaimStatus.CONTESTED: "contested",
    ClaimStatus.REFUTED: "refuted",
    ClaimStatus.STALE: "its source has changed",
}
SIGNS = {Verdict.ENTAILS: "+", Verdict.CONTRADICTS: "-"}
NONE_OPEN = "No question is open. Before you answer, check that the questions cover what the task asks."
RUNNING_DRY = "  The last searches for this question brought little. Try another way to find it, or close it."
