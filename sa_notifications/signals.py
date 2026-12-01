from django.dispatch import Signal

# Sent whenever an ApprovalRequest reaches a terminal decision (APPROVED or REJECTED).
# Provides kwargs: approval_request, decision, actor, comments, content_object
approval_decision_recorded = Signal()
