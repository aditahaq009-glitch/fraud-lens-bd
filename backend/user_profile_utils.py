"""Pure helpers for the profile page and in-app notifications.

No database code lives here, so everything can be tested with plain objects.
Notifications are built from data that already exists (reports, moderation
decisions and disputes), so no new table or migration is needed.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

MAX_NOTIFICATIONS = 50


def _label(report) -> str:
    return (
        getattr(report, "suspicious_identifier", None)
        or getattr(report, "scam_type", None)
        or "your report"
    )


def _decision_title(new_status: str) -> str:
    if new_status == "Verified":
        return "Report verified"
    if new_status == "Dismissed":
        return "Report dismissed"
    return f"Report status changed to {new_status}"


def build_notifications(
    reports,
    decisions,
    disputes,
    moderator_pending: Optional[Dict[str, int]] = None,
    now: Optional[datetime] = None,
) -> List[Dict[str, Any]]:
    """Return newest-first notifications for one user.

    reports   : the user's own reports
    decisions : moderation decisions made on the user's reports
    disputes  : disputes / appeals submitted by the user
    moderator_pending : {"reports": n, "disputes": n} for moderators only
    """
    now = now or datetime.now(timezone.utc)
    labels = {report.id: _label(report) for report in reports}
    items = []

    for report in reports:
        if report.status == "Unverified":
            items.append((
                report.created_at,
                {
                    "id": f"report-{report.id}",
                    "kind": "report",
                    "title": "Report awaiting review",
                    "message": (
                        f"Your report about {_label(report)} was submitted "
                        "and is waiting for moderator review."
                    ),
                    "report_id": str(report.id),
                },
            ))
        elif report.status == "Disputed":
            items.append((
                report.created_at,
                {
                    "id": f"report-{report.id}",
                    "kind": "report",
                    "title": "Report under dispute",
                    "message": (
                        f"Your report about {_label(report)} has an active "
                        "dispute or appeal. A moderator will review it."
                    ),
                    "report_id": str(report.id),
                },
            ))

    for decision in decisions:
        label = labels.get(decision.report_id, "your report")
        items.append((
            decision.created_at,
            {
                "id": f"decision-{decision.id}",
                "kind": "moderation",
                "title": _decision_title(decision.new_status),
                "message": f"{label}: {decision.reason}",
                "report_id": str(decision.report_id),
            },
        ))

    for dispute in disputes:
        kind_text = dispute.dispute_type.lower()
        if dispute.status == "Pending":
            title = f"Your {kind_text} is under review"
            message = "A moderator has not made a decision yet."
            when = dispute.created_at
        else:
            title = f"Your {kind_text} was {dispute.status.lower()}"
            message = dispute.resolution_reason or "A moderator reviewed it."
            when = dispute.resolved_at or dispute.created_at

        items.append((
            when,
            {
                "id": f"dispute-{dispute.id}",
                "kind": "dispute",
                "title": title,
                "message": message,
                "report_id": str(dispute.report_id),
            },
        ))

    if moderator_pending:
        if moderator_pending.get("reports", 0) > 0:
            items.append((
                now,
                {
                    "id": "queue-reports",
                    "kind": "queue",
                    "title": "Reports awaiting review",
                    "message": (
                        f"{moderator_pending['reports']} report(s) are "
                        "waiting in the moderation queue."
                    ),
                    "report_id": None,
                },
            ))
        if moderator_pending.get("disputes", 0) > 0:
            items.append((
                now,
                {
                    "id": "queue-disputes",
                    "kind": "queue",
                    "title": "Disputes awaiting review",
                    "message": (
                        f"{moderator_pending['disputes']} dispute(s) or "
                        "appeal(s) are waiting for a decision."
                    ),
                    "report_id": None,
                },
            ))

    def sort_key(entry):
        when = entry[0] or now
        return when if when.tzinfo else when.replace(tzinfo=timezone.utc)

    items.sort(key=sort_key, reverse=True)

    result = []
    for when, item in items[:MAX_NOTIFICATIONS]:
        item["created_at"] = (when or now).isoformat()
        result.append(item)
    return result