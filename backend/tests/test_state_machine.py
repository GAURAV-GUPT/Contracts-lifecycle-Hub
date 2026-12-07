"""Pure unit tests for the contract lifecycle state machine and approval rules."""
from datetime import date
from decimal import Decimal

import pytest

from app.models import ContractStatus as S
from app.models import ContractType, Role
from app.state_machine import (
    Event,
    InvalidTransition,
    add_months,
    allowed_events,
    next_status,
    required_approval_roles,
)

FIN, EXEC = Decimal("50000"), Decimal("250000")


class TestTransitions:
    def test_submit_moves_draft_to_pending_approval(self):
        assert next_status(S.DRAFT, Event.SUBMIT) == S.PENDING_APPROVAL

    def test_approval_moves_to_approved(self):
        assert next_status(S.PENDING_APPROVAL, Event.APPROVE) == S.APPROVED

    def test_rejection_returns_contract_to_draft(self):
        assert next_status(S.PENDING_APPROVAL, Event.REJECT) == S.DRAFT

    def test_signature_flow(self):
        assert next_status(S.APPROVED, Event.SEND_FOR_SIGNATURE) == S.OUT_FOR_SIGNATURE
        assert next_status(S.OUT_FOR_SIGNATURE, Event.SIGNED) == S.ACTIVE
        assert next_status(S.OUT_FOR_SIGNATURE, Event.SIGNATURE_DECLINED) == S.APPROVED

    def test_active_contract_can_end(self):
        assert next_status(S.ACTIVE, Event.TERMINATE) == S.TERMINATED
        assert next_status(S.ACTIVE, Event.EXPIRE) == S.EXPIRED

    @pytest.mark.parametrize("status,event", [
        (S.DRAFT, Event.SIGNED),
        (S.DRAFT, Event.APPROVE),
        (S.APPROVED, Event.SUBMIT),
        (S.TERMINATED, Event.SUBMIT),
        (S.EXPIRED, Event.TERMINATE),
    ])
    def test_invalid_transitions_raise(self, status, event):
        with pytest.raises(InvalidTransition):
            next_status(status, event)

    def test_terminal_states_allow_nothing(self):
        assert allowed_events(S.TERMINATED) == set()
        assert allowed_events(S.EXPIRED) == set()

    def test_allowed_events_for_active(self):
        assert allowed_events(S.ACTIVE) == {Event.TERMINATE, Event.EXPIRE}


class TestApprovalRules:
    def test_low_value_needs_legal_only(self):
        assert required_approval_roles(ContractType.MSA, Decimal("10000"), FIN, EXEC) == [Role.LEGAL]

    def test_no_value_needs_legal_only(self):
        assert required_approval_roles(ContractType.NDA, None, FIN, EXEC) == [Role.LEGAL]

    def test_finance_threshold_is_inclusive(self):
        assert required_approval_roles(ContractType.MSA, FIN, FIN, EXEC) == [Role.LEGAL, Role.FINANCE]

    def test_high_value_needs_full_chain_in_order(self):
        assert required_approval_roles(ContractType.SOW, Decimal("300000"), FIN, EXEC) == [
            Role.LEGAL, Role.FINANCE, Role.EXECUTIVE,
        ]


class TestAddMonths:
    def test_simple(self):
        assert add_months(date(2026, 1, 15), 12) == date(2027, 1, 15)

    def test_clamps_to_month_end(self):
        assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
