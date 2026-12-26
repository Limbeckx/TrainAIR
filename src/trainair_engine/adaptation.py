"""Feedback never mutates an approved plan by itself.

The proposal builder consumes the existing ``rider-feedback.schema.json``
shape (``report_type`` and ``context.session_id``) and emits the existing
``plan-change-proposal.schema.json`` pending shape. It requires caller-supplied
identity and timestamp values; the pure core never reads a clock or creates
random identifiers.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any


_ADAPTATION_TRIGGERS = {"pain", "illness", "reschedule", "missed_session"}
_FEEDBACK_REPORT_TYPES = {"rpe", "pain", "illness", "reschedule"}


def _feedback_trigger(feedback: dict[str, Any]) -> str:
    if not isinstance(feedback, dict):
        raise ValueError("feedback must be an object")
    return feedback.get("report_type", feedback.get("trigger"))


def _feedback_session_id(feedback: dict[str, Any]) -> str:
    context = feedback.get("context", {})
    if not isinstance(context, dict):
        raise ValueError("feedback context must be an object")
    session_id = context.get("session_id", feedback.get("session_id"))
    if not isinstance(session_id, str) or not session_id:
        raise ValueError("feedback requires a synthetic context.session_id")
    return session_id


def assert_no_automatic_adaptation(feedback: dict[str, Any], approved_plan: dict[str, Any] | None = None) -> dict[str, str]:
    """Return a pending marker and prove the supplied approved plan is unchanged.

    This marker deliberately accepts any valid feedback report variant, including
    activity-only context. It does not create a session-specific proposal.
    """
    trigger = _feedback_trigger(feedback)
    if trigger not in _FEEDBACK_REPORT_TYPES and not (
        trigger in _ADAPTATION_TRIGGERS and feedback.get("synthetic") is True
    ):
        raise ValueError("unsupported feedback report_type")
    before = deepcopy(approved_plan) if approved_plan is not None else None
    # Deliberately do not mutate approved_plan. The caller can compare it with
    # ``before``; the returned marker has no approved-plan effect.
    assert approved_plan == before
    return {"proposal_status": "pending", "approved_plan_mutation": "false"}


def make_pending_plan_change_proposal(
    feedback: dict[str, Any],
    approved_plan: dict[str, Any],
    *,
    proposal_id: str,
    created_at: str,
) -> dict[str, Any]:
    """Build a pending session proposal without changing the approved plan.

    ``review_required`` is an explicitly open placeholder change type, not a
    training or clinical decision. Callers must supply synthetic test data and
    a session-linked feedback context; no automatic plan change is approved.
    """
    trigger = _feedback_trigger(feedback)
    if trigger not in _ADAPTATION_TRIGGERS:
        raise ValueError("unsupported synthetic adaptation trigger")
    session_id = _feedback_session_id(feedback)
    if approved_plan.get("synthetic") is False or feedback.get("synthetic") is False:
        raise ValueError("adaptation fixtures must be synthetic")
    if feedback.get("rider_id") != approved_plan.get("rider_id"):
        raise ValueError("feedback and approved plan must belong to the same synthetic rider")
    if not isinstance(proposal_id, str) or not isinstance(created_at, str):
        raise ValueError("proposal_id and created_at must be caller-supplied strings")
    # Snapshot first; no operation below writes to approved_plan.
    before = deepcopy(approved_plan)
    change: dict[str, str] = {"session_id": session_id, "change_type": "review_required"}
    if trigger == "reschedule":
        requested_date = feedback.get("report", {}).get("requested_date")
        if not isinstance(requested_date, str) or not requested_date:
            raise ValueError("reschedule feedback requires report.requested_date")
        change["new_date"] = requested_date
    proposal = {
        "rider_id": feedback["rider_id"],
        "proposal_id": proposal_id,
        "base_plan": {
            "plan_id": approved_plan["plan_id"],
            "plan_version": approved_plan["plan_version"],
        },
        "trigger": trigger,
        "reason": "Synthetic feedback requires rider review; no automatic plan change is approved.",
        "proposed_changes": [change],
        "proposal_status": "pending",
        "created_at": created_at,
    }
    assert approved_plan == before
    return proposal
