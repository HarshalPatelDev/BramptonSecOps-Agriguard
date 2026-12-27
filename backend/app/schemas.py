from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator


Zone = Annotated[str, Field(min_length=1, max_length=80)]
CurrencyCode = Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
Priority = Literal["Act now", "Next up", "Plan a fix", "Keep an eye on it", "Good to know"]


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    slug: str = Field(min_length=1, max_length=80)
    city: str = Field(default="", max_length=100)
    region: str = Field(default="", max_length=100)
    country: str = Field(default="", max_length=80)
    staff_count: int | None = Field(default=None, ge=1)
    currency_code: CurrencyCode = "USD"


class OrganizationRead(OrganizationCreate):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime


class AssetCreate(BaseModel):
    organization_id: UUID
    slug: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=180)
    category: str = Field(default="Other", max_length=100)
    brand_slug: str | None = Field(default=None, max_length=100)
    logo_url: HttpUrl | None = None
    purpose: str = Field(default="", max_length=3000)
    owner: str | None = Field(default=None, max_length=160)
    business_consequence: str = Field(default="", max_length=3000)
    zone: Zone
    criticality: int = Field(default=3, ge=1, le=5)
    internet_exposed: bool = False
    remote_vendor_access: bool = False
    vendor_access_mode: str = Field(default="none", max_length=32)
    mfa_enabled: bool | None = None
    backups_tested: bool | None = None
    access_reviewed: bool | None = None
    logging_enabled: bool | None = None
    admin_accounts_separated: bool | None = None

    @field_validator("logo_url")
    @classmethod
    def logo_url_must_use_https(cls, value: HttpUrl | None) -> HttpUrl | None:
        if value is not None and value.scheme != "https":
            raise ValueError("logo_url must use HTTPS")
        return value


class AssetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    slug: str
    name: str
    category: str
    brand_slug: str | None
    logo_url: str | None
    purpose: str
    owner: str | None
    business_consequence: str
    zone: Zone
    criticality: int
    internet_exposed: bool
    remote_vendor_access: bool
    vendor_access_mode: str
    mfa_enabled: bool | None
    backups_tested: bool | None
    access_reviewed: bool | None
    logging_enabled: bool | None
    admin_accounts_separated: bool | None
    created_at: datetime
    updated_at: datetime


class ConnectionCreate(BaseModel):
    source_asset_id: UUID
    target_asset_id: UUID
    relationship_type: str = Field(default="depends_on", max_length=80)
    remote_access: bool = False
    always_on: bool = False
    approved: bool | None = None
    mfa_enabled: bool | None = None
    encrypted: bool | None = None
    notes: str = Field(default="", max_length=3000)


class ConnectionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_asset_id: UUID
    target_asset_id: UUID
    relationship_type: str
    remote_access: bool
    always_on: bool
    approved: bool | None
    mfa_enabled: bool | None
    encrypted: bool | None
    notes: str
    created_at: datetime


class RiskFindingInternal(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    asset_id: UUID | None
    connection_id: UUID | None
    rule_key: str
    subject_key: str
    title: str
    rationale: str
    recommendation: str
    score: int = Field(ge=0, le=100)
    priority: Priority
    framework_mappings: dict[str, list[str]]
    status: str
    evaluated_at: datetime


class FindingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    asset_id: UUID | None
    connection_id: UUID | None
    subject_key: str
    title: str
    rationale: str
    recommendation: str
    score: int = Field(ge=0, le=100)
    priority: Priority
    status: str
    evaluated_at: datetime


class OperationalBatchCreate(BaseModel):
    organization_id: UUID
    reference: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=180)
    workflow_stage: str = Field(min_length=1, max_length=100)
    business_unit: str = Field(default="", max_length=120)
    description: str = Field(default="", max_length=5000)
    estimated_value: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    currency_code: CurrencyCode = "USD"
    status: str = Field(default="in_progress", max_length=32)
    planned_at: datetime | None = None
    notes: str = Field(default="", max_length=5000)


class OperationalBatchRead(OperationalBatchCreate):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime


class OperationalIssueCreate(BaseModel):
    organization_id: UUID
    batch_id: UUID | None = None
    asset_id: UUID | None = None
    risk_finding_id: UUID | None = None
    title: str = Field(min_length=1, max_length=180)
    issue_type: str = Field(default="Business disruption", max_length=100)
    description: str = Field(default="", max_length=5000)
    workflow_stage: str = Field(min_length=1, max_length=100)
    direct_loss_amount: Decimal = Field(default=Decimal("0"), ge=0, max_digits=12, decimal_places=2)
    recovered_value_amount: Decimal = Field(default=Decimal("0"), ge=0, max_digits=12, decimal_places=2)
    extra_costs_amount: Decimal = Field(default=Decimal("0"), ge=0, max_digits=12, decimal_places=2)
    currency_code: CurrencyCode = "USD"
    status: str = Field(default="open", max_length=32)
    occurred_at: datetime | None = None


class OperationalIssueRead(OperationalIssueCreate):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime


class SecurityDocChunkCreate(BaseModel):
    source_key: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1)
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    embedding: list[float] | None = Field(default=None, min_length=768, max_length=768)


class SecurityDocChunkRead(SecurityDocChunkCreate):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime


class CurrencyImpactSummary(BaseModel):
    currency_code: CurrencyCode
    batch_count: int
    issue_count: int
    open_issue_count: int
    gross_loss_amount: Decimal
    recovered_value_amount: Decimal
    net_loss_amount: Decimal
    extra_costs_amount: Decimal
    estimated_total_impact_amount: Decimal


class OperationsSummary(BaseModel):
    batch_count: int
    issue_count: int
    open_issue_count: int
    by_currency: list[CurrencyImpactSummary]


class OrganizationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    currency_code: CurrencyCode
