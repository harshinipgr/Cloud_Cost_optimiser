from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedAtMixin, JSONType, TimestampMixin, str_enum
from app.models.enums import FindingOutcome, RunStatus, Severity

if TYPE_CHECKING:
    from app.models.cloud_account import CloudAccount
    from app.models.resource import Resource


class AnalysisRun(TimestampMixin, Base):
    """One execution of the rule and cost engines over an account's observation window."""

    __tablename__ = "analysis_runs"
    __table_args__ = (
        CheckConstraint("observation_end > observation_start", name="observation_window"),
        Index("ix_analysis_runs_account_created", "account_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    account_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("cloud_accounts.id", ondelete="CASCADE"), nullable=False
    )
    triggered_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL")
    )
    status: Mapped[RunStatus] = mapped_column(
        str_enum(RunStatus, "status"), nullable=False, default=RunStatus.QUEUED
    )
    observation_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    observation_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # Pricing config version used by the cost engine; set when the run computes savings.
    pricing_version: Mapped[str | None] = mapped_column(String(64))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_message: Mapped[str | None] = mapped_column(Text)

    account: Mapped[CloudAccount] = relationship(back_populates="analysis_runs")
    findings: Mapped[list[Finding]] = relationship(
        back_populates="run", cascade="all, delete-orphan", passive_deletes=True
    )


class Finding(CreatedAtMixin, Base):
    """An explainable, immutable result of one rule applied to one resource in one run.

    Savings are estimates, priced with the recorded `pricing_version`, never billing data.
    """

    __tablename__ = "findings"
    __table_args__ = (
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="confidence_range"),
        CheckConstraint("data_coverage >= 0 AND data_coverage <= 1", name="coverage_range"),
        CheckConstraint(
            "estimated_monthly_savings IS NULL OR estimated_monthly_savings >= 0",
            name="savings_non_negative",
        ),
        CheckConstraint(
            "outcome <> 'recommendation' OR "
            "(estimated_monthly_savings IS NOT NULL AND pricing_version IS NOT NULL)",
            name="recommendation_priced",
        ),
        CheckConstraint("observation_end > observation_start", name="observation_window"),
        Index("ix_findings_run_severity", "run_id", "severity"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False
    )
    resource_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("resources.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False)
    outcome: Mapped[FindingOutcome] = mapped_column(
        str_enum(FindingOutcome, "outcome"), nullable=False
    )
    severity: Mapped[Severity] = mapped_column(str_enum(Severity, "severity"), nullable=False)
    confidence: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    # Fraction of expected metric datapoints present in the window (rules require >= 0.8).
    data_coverage: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    # Metric aggregates and thresholds that made the rule fire (or not), for traceability.
    evidence: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    suggested_action: Mapped[str] = mapped_column(Text, nullable=False)
    estimated_monthly_savings: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    pricing_version: Mapped[str | None] = mapped_column(String(64))
    observation_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    observation_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    run: Mapped[AnalysisRun] = relationship(back_populates="findings")
    resource: Mapped[Resource] = relationship(back_populates="findings")
