from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONType, str_enum
from app.models.enums import ResourceType

if TYPE_CHECKING:
    from app.models.analysis import Finding
    from app.models.cloud_account import CloudAccount


class Resource(Base):
    """An inventoried cloud resource (EC2 instance, EBS volume, S3 bucket).

    Its metric telemetry lives in MongoDB (`metric_samples`), keyed by this row's `id`.
    """

    __tablename__ = "resources"
    # Also the lookup index for "resources of type X in account Y" (leftmost prefix).
    __table_args__ = (UniqueConstraint("account_id", "resource_type", "provider_resource_id"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    account_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("cloud_accounts.id", ondelete="CASCADE"), nullable=False
    )
    resource_type: Mapped[ResourceType] = mapped_column(
        str_enum(ResourceType, "resource_type"), nullable=False
    )
    # Provider identifier, e.g. i-0abc..., vol-0abc..., or a bucket name.
    provider_resource_id: Mapped[str] = mapped_column(String(255), nullable=False)
    region: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str | None] = mapped_column(String(255))
    state: Mapped[str | None] = mapped_column(String(32))
    # Type-specific configuration: instance type, volume size/type, storage class, ...
    attributes: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    tags: Mapped[dict[str, str]] = mapped_column(JSONType, nullable=False, default=dict)
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    account: Mapped[CloudAccount] = relationship(back_populates="resources")
    findings: Mapped[list[Finding]] = relationship(
        back_populates="resource", cascade="all, delete-orphan", passive_deletes=True
    )
