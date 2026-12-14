"""Model constraints, exercised on SQLite (which enforces CHECK and, with the pragma, FKs).

PostgreSQL-specific behaviour is covered by tests/integration.
"""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models import (
    AccountMode,
    AnalysisRun,
    CloudAccount,
    Finding,
    FindingOutcome,
    Resource,
    ResourceType,
    Severity,
    User,
)

END = datetime(2026, 12, 1, tzinfo=UTC)
START = END - timedelta(days=14)


@pytest.fixture
def session() -> Iterator[Session]:
    engine = create_engine("sqlite://")

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _record) -> None:  # type: ignore[no-untyped-def]
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s
    engine.dispose()


def _graph(s: Session) -> tuple[User, CloudAccount, Resource, AnalysisRun]:
    user = User(email="a@example.com", password_hash="argon2-hash")
    account = CloudAccount(owner=user, name="sandbox", simulation_seed=42)
    resource = Resource(
        account=account,
        resource_type=ResourceType.EC2_INSTANCE,
        provider_resource_id="i-0123456789abcdef0",
        region="us-east-1",
        attributes={"instance_type": "m5.large"},
    )
    run = AnalysisRun(account=account, observation_start=START, observation_end=END)
    s.add_all([user, account, resource, run])
    s.flush()
    return user, account, resource, run


def _finding(run: AnalysisRun, resource: Resource, **overrides: object) -> Finding:
    values: dict[str, object] = {
        "run": run,
        "resource": resource,
        "rule_id": "ec2.idle_instance",
        "outcome": FindingOutcome.RECOMMENDATION,
        "severity": Severity.HIGH,
        "confidence": Decimal("0.9"),
        "data_coverage": Decimal("0.97"),
        "evidence": {"cpu_p95": 2.1, "network_in_p95_bytes": 1200},
        "explanation": "CPU p95 below 5% and network idle for 14 days.",
        "suggested_action": "Stop or downsize the instance.",
        "estimated_monthly_savings": Decimal("62.05"),
        "pricing_version": "2026-12-v1",
        "observation_start": START,
        "observation_end": END,
    }
    values.update(overrides)
    return Finding(**values)


def test_full_graph_round_trips_with_defaults(session: Session) -> None:
    _, account, resource, run = _graph(session)
    session.add(_finding(run, resource))
    session.commit()

    assert account.mode is AccountMode.SIMULATION
    assert account.regions == []
    assert run.status == "queued"
    stored = session.scalars(select(Finding)).one()
    assert stored.currency == "USD"
    assert stored.created_at is not None


def test_aws_account_requires_role_arn(session: Session) -> None:
    user = User(email="b@example.com", password_hash="h")
    session.add(CloudAccount(owner=user, name="prod", mode=AccountMode.AWS))
    with pytest.raises(IntegrityError, match="aws_requires_role"):
        session.flush()


def test_recommendation_must_carry_priced_savings(session: Session) -> None:
    _, _, resource, run = _graph(session)
    session.add(_finding(run, resource, estimated_monthly_savings=None))
    with pytest.raises(IntegrityError, match="recommendation_priced"):
        session.flush()


def test_insufficient_data_finding_may_omit_savings(session: Session) -> None:
    _, _, resource, run = _graph(session)
    session.add(
        _finding(
            run,
            resource,
            outcome=FindingOutcome.INSUFFICIENT_DATA,
            severity=Severity.INFO,
            data_coverage=Decimal("0.4"),
            estimated_monthly_savings=None,
            pricing_version=None,
        )
    )
    session.flush()


@pytest.mark.parametrize(
    ("field", "value", "constraint"),
    [
        ("confidence", Decimal("1.2"), "confidence_range"),
        ("data_coverage", Decimal("-0.1"), "coverage_range"),
        ("estimated_monthly_savings", Decimal("-5"), "savings_non_negative"),
        ("observation_end", START, "observation_window"),
    ],
)
def test_finding_check_constraints(
    session: Session, field: str, value: object, constraint: str
) -> None:
    _, _, resource, run = _graph(session)
    session.add(_finding(run, resource, **{field: value}))
    with pytest.raises(IntegrityError, match=constraint):
        session.flush()


def test_unknown_enum_value_is_rejected(session: Session) -> None:
    _, _, resource, run = _graph(session)
    session.add(_finding(run, resource, severity="catastrophic"))
    with pytest.raises(StatementError):
        session.flush()


def test_duplicate_resource_in_account_is_rejected(session: Session) -> None:
    _, account, _, _ = _graph(session)
    session.add(
        Resource(
            account=account,
            resource_type=ResourceType.EC2_INSTANCE,
            provider_resource_id="i-0123456789abcdef0",
            region="us-east-1",
        )
    )
    with pytest.raises(IntegrityError):
        session.flush()


def test_deleting_user_cascades_to_owned_data(session: Session) -> None:
    user, _, resource, run = _graph(session)
    session.add(_finding(run, resource))
    session.commit()

    session.delete(user)
    session.commit()

    for model in (CloudAccount, Resource, AnalysisRun, Finding):
        assert session.scalar(select(func.count()).select_from(model)) == 0
