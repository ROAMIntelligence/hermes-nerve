"""The orchestrator grant env var is the only return path out of ORCH_REVIEW.

Rail block [174] (``hermes kanban decide --grant N``) records a bounded grant in
``task_events``; the kanban dispatcher stamps ``HERMES_NERVE_TOKEN_GRANT`` on the one
worker run it re-admits. These tests pin the nerve side of that contract: the grant is
process-scoped, bounded by the contract base, and fails closed on any malformed value.
"""

from __future__ import annotations

import pytest

from hermes_nerve.work import nerve

BASE = 1_030_000


class _Contract:
    def __init__(self, allocated: int = BASE) -> None:
        self.allocated_tokens = allocated


class _Supervisor:
    def _contract_for_identity(self, identity, allow_stale=True):  # noqa: ANN001, ARG002
        return _Contract()


@pytest.fixture()
def supervisor(monkeypatch):
    monkeypatch.setattr(
        nerve,
        "budget_extension_state",
        lambda _s, _i: {"extension_tokens": 0, "extension_round": 0},
    )
    monkeypatch.delenv("HERMES_NERVE_TOKEN_GRANT", raising=False)
    return _Supervisor()


def test_no_grant_leaves_the_target_untouched(supervisor):
    assert nerve.effective_token_target(supervisor, object()) == (BASE, BASE, 0, 0)


def test_grant_raises_the_target_by_exactly_the_granted_tokens(supervisor, monkeypatch):
    monkeypatch.setenv("HERMES_NERVE_TOKEN_GRANT", "257500")
    assert nerve.effective_token_target(supervisor, object()) == (
        1_287_500,
        BASE,
        257_500,
        1,
    )


@pytest.mark.parametrize("raw", ["", "   ", "abc", "257500.0", "-5", "0", "1e6", "True"])
def test_malformed_or_nonpositive_grants_fail_closed(supervisor, monkeypatch, raw):
    monkeypatch.setenv("HERMES_NERVE_TOKEN_GRANT", raw)
    assert nerve.effective_token_target(supervisor, object()) == (BASE, BASE, 0, 0)


def test_a_grant_cannot_raise_the_ceiling_past_twice_the_base(supervisor, monkeypatch):
    monkeypatch.setenv("HERMES_NERVE_TOKEN_GRANT", "5000000")
    assert nerve.effective_token_target(supervisor, object()) == (
        2 * BASE,
        BASE,
        BASE,
        1,
    )


def test_grant_is_additive_with_an_automatic_extension(supervisor, monkeypatch):
    monkeypatch.setattr(
        nerve,
        "budget_extension_state",
        lambda _s, _i: {"extension_tokens": 250_000, "extension_round": 1},
    )
    monkeypatch.setenv("HERMES_NERVE_TOKEN_GRANT", "300000")
    assert nerve.effective_token_target(supervisor, object()) == (
        BASE + 550_000,
        BASE,
        550_000,
        1,
    )
