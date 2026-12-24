import uuid
from datetime import datetime, timezone

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import mapped_column, relationship

from app.database import Base


def utc_now():
    return datetime.now(timezone.utc)


class Organization(Base):
    __tablename__ = "organizations"

    id = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = mapped_column(String(160), nullable=False)
    slug = mapped_column(String(80), nullable=False, unique=True, index=True)
    city = mapped_column(String(100), nullable=False, default="")
    region = mapped_column(String(100), nullable=False, default="")
    country = mapped_column(String(80), nullable=False, default="Canada")
    staff_count = mapped_column(Integer, nullable=True)
    currency_code = mapped_column(String(3), nullable=False, default="USD")
    created_at = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    assets = relationship("Asset", back_populates="organization", cascade="all, delete-orphan")
    batches = relationship("OperationalBatch", back_populates="organization", cascade="all, delete-orphan")


class Asset(Base):
    __tablename__ = "assets"
    __table_args__ = (
        UniqueConstraint("organization_id", "slug", name="uq_asset_org_slug"),
        CheckConstraint("criticality BETWEEN 1 AND 5", name="ck_asset_criticality"),
        Index("ix_assets_org_zone", "organization_id", "zone"),
    )

    id = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = mapped_column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    slug = mapped_column(String(100), nullable=False)
    name = mapped_column(String(180), nullable=False)
    category = mapped_column(String(100), nullable=False, default="Other")
    brand_slug = mapped_column(String(100), nullable=True)
    logo_url = mapped_column(String(500), nullable=True)
    purpose = mapped_column(Text, nullable=False, default="")
    owner = mapped_column(String(160), nullable=True)
    business_consequence = mapped_column(Text, nullable=False, default="")
    zone = mapped_column(String(80), nullable=False)
    criticality = mapped_column(Integer, nullable=False, default=3)
    internet_exposed = mapped_column(Boolean, nullable=False, default=False)
    remote_vendor_access = mapped_column(Boolean, nullable=False, default=False)
    vendor_access_mode = mapped_column(String(32), nullable=False, default="none")
    mfa_enabled = mapped_column(Boolean, nullable=True)
    backups_tested = mapped_column(Boolean, nullable=True)
    access_reviewed = mapped_column(Boolean, nullable=True)
    logging_enabled = mapped_column(Boolean, nullable=True)
    admin_accounts_separated = mapped_column(Boolean, nullable=True)
    created_at = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    organization = relationship("Organization", back_populates="assets")
    outgoing_connections = relationship("Connection", foreign_keys="Connection.source_asset_id", back_populates="source_asset")
    incoming_connections = relationship("Connection", foreign_keys="Connection.target_asset_id", back_populates="target_asset")


class Connection(Base):
    __tablename__ = "connections"
    __table_args__ = (
        UniqueConstraint("source_asset_id", "target_asset_id", "relationship_type", name="uq_connection_edge"),
        CheckConstraint("source_asset_id <> target_asset_id", name="ck_connection_not_self"),
        Index("ix_connections_target", "target_asset_id"),
    )

    id = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_asset_id = mapped_column(UUID(as_uuid=True), ForeignKey("assets.id", ondelete="CASCADE"), nullable=False)
    target_asset_id = mapped_column(UUID(as_uuid=True), ForeignKey("assets.id", ondelete="CASCADE"), nullable=False)
    relationship_type = mapped_column(String(80), nullable=False, default="depends_on")
    remote_access = mapped_column(Boolean, nullable=False, default=False)
    always_on = mapped_column(Boolean, nullable=False, default=False)
    approved = mapped_column(Boolean, nullable=True)
    mfa_enabled = mapped_column(Boolean, nullable=True)
    encrypted = mapped_column(Boolean, nullable=True)
    notes = mapped_column(Text, nullable=False, default="")
    created_at = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    source_asset = relationship("Asset", foreign_keys=[source_asset_id], back_populates="outgoing_connections")
    target_asset = relationship("Asset", foreign_keys=[target_asset_id], back_populates="incoming_connections")


class RiskFinding(Base):
    __tablename__ = "risk_findings"
    __table_args__ = (
        UniqueConstraint("organization_id", "rule_key", "subject_key", name="uq_finding_org_rule_subject"),
        CheckConstraint("score BETWEEN 0 AND 100", name="ck_finding_score"),
        Index("ix_findings_org_priority", "organization_id", "priority"),
    )

    id = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = mapped_column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    asset_id = mapped_column(UUID(as_uuid=True), ForeignKey("assets.id", ondelete="CASCADE"), nullable=True)
    connection_id = mapped_column(UUID(as_uuid=True), ForeignKey("connections.id", ondelete="CASCADE"), nullable=True)
    rule_key = mapped_column(String(100), nullable=False)
    subject_key = mapped_column(String(180), nullable=False)
    title = mapped_column(String(220), nullable=False)
    rationale = mapped_column(Text, nullable=False)
    recommendation = mapped_column(Text, nullable=False)
    score = mapped_column(Integer, nullable=False)
    priority = mapped_column(String(32), nullable=False)
    framework_mappings = mapped_column(JSONB, nullable=False, default=dict)
    status = mapped_column(String(24), nullable=False, default="open")
    evaluated_at = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    asset = relationship("Asset")
    connection = relationship("Connection")


class OperationalBatch(Base):
    __tablename__ = "operational_batches"
    __table_args__ = (
        Index("ix_batches_org_stage", "organization_id", "workflow_stage"),
        CheckConstraint("estimated_value IS NULL OR estimated_value >= 0", name="ck_batch_value_nonnegative"),
        CheckConstraint("currency_code ~ '^[A-Z]{3}$'", name="ck_batch_currency_code"),
    )

    id = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = mapped_column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    reference = mapped_column(String(100), nullable=False)
    name = mapped_column(String(180), nullable=False)
    workflow_stage = mapped_column(String(100), nullable=False)
    business_unit = mapped_column(String(120), nullable=False, default="")
    description = mapped_column(Text, nullable=False, default="")
    estimated_value = mapped_column(Numeric(12, 2), nullable=True)
    currency_code = mapped_column(String(3), nullable=False, default="USD")
    status = mapped_column(String(32), nullable=False, default="in_progress")
    planned_at = mapped_column(DateTime(timezone=True), nullable=True)
    notes = mapped_column(Text, nullable=False, default="")
    created_at = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    organization = relationship("Organization", back_populates="batches")
    issues = relationship("OperationalIssue", back_populates="batch")


class OperationalIssue(Base):
    __tablename__ = "operational_issues"
    __table_args__ = (
        CheckConstraint("direct_loss_amount >= 0", name="ck_issue_loss_nonnegative"),
        CheckConstraint("recovered_value_amount >= 0", name="ck_issue_recovered_nonnegative"),
        CheckConstraint("extra_costs_amount >= 0", name="ck_issue_extra_costs_nonnegative"),
        CheckConstraint("currency_code ~ '^[A-Z]{3}$'", name="ck_issue_currency_code"),
        Index("ix_issues_batch", "batch_id"),
    )

    id = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = mapped_column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    batch_id = mapped_column(UUID(as_uuid=True), ForeignKey("operational_batches.id", ondelete="SET NULL"), nullable=True)
    asset_id = mapped_column(UUID(as_uuid=True), ForeignKey("assets.id", ondelete="SET NULL"), nullable=True)
    risk_finding_id = mapped_column(UUID(as_uuid=True), ForeignKey("risk_findings.id", ondelete="SET NULL"), nullable=True)
    title = mapped_column(String(180), nullable=False)
    issue_type = mapped_column(String(100), nullable=False, default="Business disruption")
    description = mapped_column(Text, nullable=False, default="")
    workflow_stage = mapped_column(String(100), nullable=False)
    direct_loss_amount = mapped_column(Numeric(12, 2), nullable=False, default=0)
    recovered_value_amount = mapped_column(Numeric(12, 2), nullable=False, default=0)
    extra_costs_amount = mapped_column(Numeric(12, 2), nullable=False, default=0)
    currency_code = mapped_column(String(3), nullable=False, default="USD")
    status = mapped_column(String(32), nullable=False, default="open")
    occurred_at = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    created_at = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    batch = relationship("OperationalBatch", back_populates="issues")
    asset = relationship("Asset")
    risk_finding = relationship("RiskFinding")


class SecurityDocChunk(Base):
    __tablename__ = "security_doc_chunks"
    __table_args__ = (Index("ix_doc_chunks_source", "source_key"),)

    id = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_key = mapped_column(String(200), nullable=False)
    content = mapped_column(Text, nullable=False)
    metadata_json = mapped_column("metadata", JSONB, nullable=False, default=dict)
    embedding = mapped_column(Vector(768), nullable=True)
    created_at = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
