from contextlib import asynccontextmanager
from collections import defaultdict
from decimal import Decimal
import os
from uuid import UUID

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db, initialize_database
from app.models import Asset, Connection, OperationalBatch, OperationalIssue, Organization, RiskFinding
from app.rules_engine import evaluate_risks
from app.schemas import (
    AssetCreate,
    AssetRead,
    ConnectionCreate,
    ConnectionRead,
    FindingRead,
    CurrencyImpactSummary,
    OperationalBatchRead,
    OperationalIssueRead,
    OrganizationSummary,
    OperationsSummary,
)

load_dotenv()


def _cors_origins() -> list[str]:
    configured = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
    return [origin.strip() for origin in configured.split(",") if origin.strip()]


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize_database()
    yield


app = FastAPI(
    title="AgriGuard Risk Planner API",
    version="0.1.0",
    description="Domain-agnostic SMB inventory, deterministic risk findings, declared dependencies, and operational impact.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


def _organization(db: Session, organization_id: UUID) -> Organization:
    organization = db.get(Organization, organization_id)
    if organization is None:
        raise HTTPException(status_code=404, detail="Organization not found")
    return organization


def _lock_organization(db: Session, organization_id: UUID) -> Organization:
    organization = db.scalar(
        select(Organization)
        .where(Organization.id == organization_id)
        .with_for_update()
    )
    if organization is None:
        raise HTTPException(status_code=404, detail="Organization not found")
    return organization


def _constraint_name(error: IntegrityError) -> str | None:
    return getattr(getattr(error.orig, "diag", None), "constraint_name", None)


@app.get("/health")
@app.get("/api/health", include_in_schema=False)
def health():
    return {"status": "ok"}


@app.get("/api/organizations", response_model=list[OrganizationSummary])
def list_organizations(db: Session = Depends(get_db)):
    return db.scalars(select(Organization).order_by(Organization.name)).all()


@app.get("/api/assets", response_model=list[AssetRead])
def list_assets(organization_id: UUID | None = None, db: Session = Depends(get_db)):
    query = select(Asset).order_by(Asset.name)
    if organization_id:
        query = query.where(Asset.organization_id == organization_id)
    return db.scalars(query).all()


def _recalculate_findings(db: Session, organization: Organization) -> list[RiskFinding]:
    assets = db.scalars(select(Asset).where(Asset.organization_id == organization.id)).all()
    connections = db.scalars(
        select(Connection)
        .join(Asset, Connection.source_asset_id == Asset.id)
        .where(Asset.organization_id == organization.id)
    ).all()
    assessed = evaluate_risks(assets, connections)
    active_keys = set()
    for item in assessed:
        active_keys.add((item.rule_key, item.subject_key))
        finding = db.scalar(select(RiskFinding).where(
            RiskFinding.organization_id == organization.id,
            RiskFinding.rule_key == item.rule_key,
            RiskFinding.subject_key == item.subject_key,
        ))
        if finding is None:
            finding = RiskFinding(
                organization_id=organization.id,
                rule_key=item.rule_key,
                subject_key=item.subject_key,
                status="open",
            )
            db.add(finding)
        elif finding.status == "resolved":
            finding.status = "open"
        finding.asset_id = item.asset_id
        finding.connection_id = item.connection_id
        finding.title = item.title
        finding.rationale = item.rationale
        finding.recommendation = item.recommendation
        finding.score = item.score
        finding.priority = item.priority
        finding.framework_mappings = item.framework_mappings

    for finding in db.scalars(select(RiskFinding).where(
        RiskFinding.organization_id == organization.id,
        RiskFinding.status == "open",
    )).all():
        if (finding.rule_key, finding.subject_key) not in active_keys:
            finding.status = "resolved"

    db.flush()
    return db.scalars(select(RiskFinding).where(
        RiskFinding.organization_id == organization.id,
        RiskFinding.status == "open",
    )).all()


@app.post("/api/assets", response_model=AssetRead, status_code=status.HTTP_201_CREATED)
def create_asset(payload: AssetCreate, db: Session = Depends(get_db)):
    organization = _lock_organization(db, payload.organization_id)
    asset_data = payload.model_dump(mode="python")
    if asset_data["logo_url"] is not None:
        asset_data["logo_url"] = str(asset_data["logo_url"])
    asset = Asset(**asset_data)
    db.add(asset)
    try:
        db.flush()
        _recalculate_findings(db, organization)
        db.commit()
        db.refresh(asset)
    except IntegrityError as error:
        db.rollback()
        if _constraint_name(error) == "uq_asset_org_slug":
            raise HTTPException(status_code=409, detail="An asset with this slug already exists for the organization") from error
        raise
    return asset


@app.get("/api/connections", response_model=list[ConnectionRead])
def list_connections(organization_id: UUID | None = None, db: Session = Depends(get_db)):
    query = select(Connection).join(Asset, Connection.source_asset_id == Asset.id).order_by(Connection.created_at)
    if organization_id:
        query = query.where(Asset.organization_id == organization_id)
    return db.scalars(query).all()


@app.post("/api/connections", response_model=ConnectionRead, status_code=status.HTTP_201_CREATED)
def create_connection(payload: ConnectionCreate, db: Session = Depends(get_db)):
    source = db.get(Asset, payload.source_asset_id)
    target = db.get(Asset, payload.target_asset_id)
    if source is None or target is None:
        raise HTTPException(status_code=404, detail="Source or target asset not found")
    if source.organization_id != target.organization_id:
        raise HTTPException(status_code=422, detail="Connections must stay within one organization")
    _lock_organization(db, source.organization_id)
    connection = Connection(**payload.model_dump(mode="python"))
    db.add(connection)
    try:
        db.flush()
        organization = _organization(db, source.organization_id)
        _recalculate_findings(db, organization)
        db.commit()
        db.refresh(connection)
    except IntegrityError as error:
        db.rollback()
        if _constraint_name(error) in {"uq_connection_edge", "ck_connection_not_self"}:
            raise HTTPException(status_code=409, detail="This connection already exists or is invalid") from error
        raise
    return connection


@app.get("/api/findings", response_model=list[FindingRead])
def list_findings(organization_id: UUID | None = None, db: Session = Depends(get_db)):
    organizations = (
        [_organization(db, organization_id)]
        if organization_id
        else db.scalars(select(Organization).order_by(Organization.name)).all()
    )
    results = []
    for organization in organizations:
        locked_organization = _lock_organization(db, organization.id)
        results.extend(_recalculate_findings(db, locked_organization))
    db.commit()
    return sorted(results, key=lambda item: (-item.score, item.title))


@app.get("/api/operations/batches", response_model=list[OperationalBatchRead])
def list_operational_batches(organization_id: UUID | None = None, db: Session = Depends(get_db)):
    query = select(OperationalBatch).order_by(OperationalBatch.created_at.desc())
    if organization_id:
        query = query.where(OperationalBatch.organization_id == organization_id)
    return db.scalars(query).all()


@app.get("/api/operations/issues", response_model=list[OperationalIssueRead])
def list_operational_issues(organization_id: UUID | None = None, db: Session = Depends(get_db)):
    query = select(OperationalIssue).order_by(OperationalIssue.created_at.desc())
    if organization_id:
        query = query.where(OperationalIssue.organization_id == organization_id)
    return db.scalars(query).all()


@app.get("/api/operations/summary", response_model=OperationsSummary)
def operations_summary(organization_id: UUID | None = None, db: Session = Depends(get_db)):
    if organization_id:
        _organization(db, organization_id)
    batches = select(OperationalBatch)
    issues = select(OperationalIssue)
    if organization_id:
        batches = batches.where(OperationalBatch.organization_id == organization_id)
        issues = issues.where(OperationalIssue.organization_id == organization_id)
    batch_rows = db.scalars(batches).all()
    issue_rows = db.scalars(issues).all()
    currencies = defaultdict(lambda: {
        "batch_count": 0,
        "issue_count": 0,
        "open_issue_count": 0,
        "gross_loss": Decimal("0"),
        "recovered_value": Decimal("0"),
        "extra_costs": Decimal("0"),
    })
    for batch in batch_rows:
        currencies[batch.currency_code]["batch_count"] += 1
    for issue in issue_rows:
        summary = currencies[issue.currency_code]
        summary["issue_count"] += 1
        summary["open_issue_count"] += issue.status not in {"closed", "resolved"}
        summary["gross_loss"] += issue.direct_loss_amount
        summary["recovered_value"] += issue.recovered_value_amount
        summary["extra_costs"] += issue.extra_costs_amount

    by_currency = []
    for currency_code, values in sorted(currencies.items()):
        net_loss = max(Decimal("0"), values["gross_loss"] - values["recovered_value"])
        by_currency.append(CurrencyImpactSummary(
            currency_code=currency_code,
            batch_count=values["batch_count"],
            issue_count=values["issue_count"],
            open_issue_count=values["open_issue_count"],
            gross_loss_amount=values["gross_loss"],
            recovered_value_amount=values["recovered_value"],
            net_loss_amount=net_loss,
            extra_costs_amount=values["extra_costs"],
            estimated_total_impact_amount=net_loss + values["extra_costs"],
        ))
    return OperationsSummary(
        batch_count=len(batch_rows),
        issue_count=len(issue_rows),
        open_issue_count=sum(issue.status not in {"closed", "resolved"} for issue in issue_rows),
        by_currency=by_currency,
    )
