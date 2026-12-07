"""Contract lifecycle state machine and approval routing rules.

Pure functions only (no DB, no HTTP) so the business rules are easy to test and change.

    DRAFT --submit--> PENDING_APPROVAL --approve--> APPROVED --send_for_signature--> OUT_FOR_SIGNATURE
      ^                    |                           ^                                 |      |
      +------reject--------+                           +--------signature_declined-------+   signed
                                                                                                |
                                     EXPIRED <--expire-- ACTIVE <-------------------------------+
                                  TERMINATED <--terminate--+
"""
import calendar
import enum
from datetime import date
from decimal import Decimal

from .models import ContractStatus as S
from .models import ContractType, Role


class Event(str, enum.Enum):
    SUBMIT = "submit"
    APPROVE = "approve"
    REJECT = "reject"
    SEND_FOR_SIGNATURE = "send_for_signature"
    SIGNED = "signed"
    SIGNATURE_DECLINED = "signature_declined"
    TERMINATE = "terminate"
    EXPIRE = "expire"


TRANSITIONS: dict[tuple[S, Event], S] = {
    (S.DRAFT, Event.SUBMIT): S.PENDING_APPROVAL,
    (S.PENDING_APPROVAL, Event.APPROVE): S.APPROVED,
    (S.PENDING_APPROVAL, Event.REJECT): S.DRAFT,
    (S.APPROVED, Event.SEND_FOR_SIGNATURE): S.OUT_FOR_SIGNATURE,
    (S.OUT_FOR_SIGNATURE, Event.SIGNED): S.ACTIVE,
    (S.OUT_FOR_SIGNATURE, Event.SIGNATURE_DECLINED): S.APPROVED,
    (S.ACTIVE, Event.TERMINATE): S.TERMINATED,
    (S.ACTIVE, Event.EXPIRE): S.EXPIRED,
}


class InvalidTransition(Exception):
    def __init__(self, status: S, event: Event):
        super().__init__(f"Cannot '{event.value}' a contract in status '{status.value}'")
        self.status, self.event = status, event


def next_status(current: S, event: Event) -> S:
    try:
        return TRANSITIONS[(current, event)]
    except KeyError:
        raise InvalidTransition(current, event) from None


def allowed_events(current: S) -> set[Event]:
    return {event for (status, event) in TRANSITIONS if status == current}


def required_approval_roles(
    contract_type: ContractType,
    value: Decimal | None,
    finance_threshold: Decimal,
    executive_threshold: Decimal,
) -> list[Role]:
    """Sequential approval chain. Legal always reviews; value thresholds add Finance and Executive.

    Extend here for type-specific rules (e.g. EMPLOYMENT -> HR) or risk scores.
    """
    roles = [Role.LEGAL]
    if value is not None and value >= finance_threshold:
        roles.append(Role.FINANCE)
    if value is not None and value >= executive_threshold:
        roles.append(Role.EXECUTIVE)
    return roles


def add_months(d: date, months: int) -> date:
    month_index = d.month - 1 + months
    year, month = d.year + month_index // 12, month_index % 12 + 1
    return date(year, month, min(d.day, calendar.monthrange(year, month)[1]))
