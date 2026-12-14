from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONType, TimestampMixin, str_enum
from app.models.enums import AccountMode

if TYPE_CHECKING:
    from app.models.analysis import AnalysisRun
    from app.models.resource import Resource
    from app.models.user import User


class CloudAccount(TimestampMixin, Base):
    """A cloud account a user analyzes, in simulation or read-only AWS mode.

    AWS access is by STS AssumeRole only: we store the role ARN and external ID, which are
    identifiers, never access keys or secret keys.
    """

    __tablename__ = "cloud_accounts"
    __table_args__ = (
        UniqueConstraint("owner_id", "name"),
        CheckConstraint(
            "mode <> 'aws' OR (role_arn IS NOT NULL AND aws_account_id IS NOT NULL)",
            name="aws_requires_role",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    # Ownership column for Phase 4 checks; uq(owner_id, name) also serves as its index.
    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    mode: Mapped[AccountMode] = mapped_column(
        str_enum(AccountMode, "mode"), nullable=False, default=AccountMode.SIMULATION
    )
    aws_account_id: Mapped[str | None] = mapped_column(String(12))
    role_arn: Mapped[str | None] = mapped_column(String(2048))
    external_id: Mapped[str | None] = mapped_column(String(1224))
    regions: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    # Seed for the deterministic simulation provider (simulation mode only).
    simulation_seed: Mapped[int | None] = mapped_column(Integer)

    owner: Mapped[User] = relationship(back_populates="cloud_accounts")
    resources: Mapped[list[Resource]] = relationship(
        back_populates="account", cascade="all, delete-orphan", passive_deletes=True
    )
    analysis_runs: Mapped[list[AnalysisRun]] = relationship(
        back_populates="account", cascade="all, delete-orphan", passive_deletes=True
    )

    def __repr__(self) -> str:  # never include role/external IDs in logs
        return f"CloudAccount(id={self.id!s}, mode={self.mode})"
