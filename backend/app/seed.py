import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select

from app.database import SessionLocal, initialize_database
from app.models import Asset, Connection, OperationalBatch, OperationalIssue, Organization


SEED_NAMESPACE = uuid.UUID("da8b5a2a-a456-4a2d-b541-ed7b488813f3")
ORG_SLUG = "northstar-digital-services"


def stable_id(value: str) -> uuid.UUID:
    return uuid.uuid5(SEED_NAMESPACE, value)


ASSET_DATA = [
    dict(slug="microsoft-365", name="Microsoft 365", category="Productivity & identity", brand_slug="microsoft", purpose="Business email, document sharing, staff accounts, and collaboration.", owner="Operations manager", business_consequence="Staff may lose access to customer communications, proposals, and shared work.", zone="Cloud & SaaS", criticality=5, internet_exposed=True, remote_vendor_access=False, mfa_enabled=False, backups_tested=None, access_reviewed=False, logging_enabled=None, admin_accounts_separated=False),
    dict(slug="customer-portal", name="Customer portal & website", category="Cloud application", brand_slug="aws", purpose="Hosts the public website and customer self-service portal.", owner="Product lead", business_consequence="An outage can block new enquiries, customer requests, and active project updates.", zone="Cloud & SaaS", criticality=5, internet_exposed=True, remote_vendor_access=False, mfa_enabled=True, backups_tested=True, access_reviewed=False, logging_enabled=True, admin_accounts_separated=False),
    dict(slug="customer-database", name="Customer & project database", category="Database", purpose="Stores customer contact details, service requests, and project records.", owner="Product lead", business_consequence="Unavailable or altered records can delay delivery and disrupt customer commitments.", zone="Cloud & SaaS", criticality=5, internet_exposed=False, remote_vendor_access=False, mfa_enabled=None, backups_tested=False, access_reviewed=False, logging_enabled=False, admin_accounts_separated=False),
    dict(slug="stripe", name="Stripe payments", category="Payment integration", brand_slug="stripe", purpose="Processes customer invoices and online payments through the portal.", owner="Finance lead", business_consequence="Payment processing disruption can delay billing and cash collection.", zone="Vendors & Integrations", criticality=4, internet_exposed=True, remote_vendor_access=False, mfa_enabled=None, backups_tested=None, access_reviewed=False, logging_enabled=None, admin_accounts_separated=None),
    dict(slug="quickbooks", name="QuickBooks Online", category="Accounting SaaS", brand_slug="intuit", purpose="Tracks invoices, bookkeeping, and monthly financial reporting.", owner="Finance lead", business_consequence="Accounting access or record loss can delay billing, payroll, and financial close.", zone="Vendors & Integrations", criticality=4, internet_exposed=True, remote_vendor_access=False, mfa_enabled=None, backups_tested=False, access_reviewed=False, logging_enabled=None, admin_accounts_separated=False),
    dict(slug="employee-laptops", name="Employee laptops", category="Managed endpoints", brand_slug="dell", purpose="Staff use laptops for customer work, email, and business systems.", owner="IT support", business_consequence="Compromised or unavailable devices can expose business data and interrupt staff work.", zone="Endpoints & Devices", criticality=4, internet_exposed=False, remote_vendor_access=False, mfa_enabled=None, backups_tested=None, access_reviewed=False, logging_enabled=None, admin_accounts_separated=None),
    dict(slug="hubspot-crm", name="HubSpot CRM", category="Customer relationship management", brand_slug="hubspot", purpose="Tracks leads, customer contacts, and service follow-ups.", owner="Sales lead", business_consequence="Incorrect or unavailable customer records can delay follow-up and service delivery.", zone="Vendors & Integrations", criticality=4, internet_exposed=True, remote_vendor_access=False, mfa_enabled=None, backups_tested=None, access_reviewed=False, logging_enabled=None, admin_accounts_separated=None),
    dict(slug="cloud-backup", name="Cloud backup service", category="Backup & recovery", purpose="Keeps recoverable copies of business files and customer project records.", owner="IT support", business_consequence="If backups cannot be restored, customer work and internal records may be unavailable for an extended period.", zone="Cloud & SaaS", criticality=5, internet_exposed=True, remote_vendor_access=True, vendor_access_mode="on_demand", mfa_enabled=None, backups_tested=False, access_reviewed=False, logging_enabled=None, admin_accounts_separated=False),
    dict(slug="office-network", name="Office network & Wi-Fi", category="Network infrastructure", purpose="Connects employee devices to cloud services and business applications.", owner="IT support", business_consequence="Connectivity failure can prevent staff from serving customers and completing work.", zone="Network & Infrastructure", criticality=4, internet_exposed=True, remote_vendor_access=True, vendor_access_mode="on_demand", mfa_enabled=None, backups_tested=None, access_reviewed=False, logging_enabled=None, admin_accounts_separated=False),
    dict(slug="managed-it", name="Managed IT support", category="IT service provider", purpose="Provides remote device, network, and cloud account support.", owner="Operations manager", business_consequence="Delayed or unauthorized support can extend outages or expose important business systems.", zone="Vendors & Integrations", criticality=4, internet_exposed=True, remote_vendor_access=True, vendor_access_mode="on_demand", mfa_enabled=None, backups_tested=None, access_reviewed=False, logging_enabled=None, admin_accounts_separated=False),
    dict(slug="github", name="GitHub", category="Software development", brand_slug="github", purpose="Stores source code and manages website releases.", owner="Product lead", business_consequence="Unauthorized code changes can affect the customer portal and expose deployment credentials.", zone="Cloud & SaaS", criticality=4, internet_exposed=True, remote_vendor_access=False, mfa_enabled=None, backups_tested=None, access_reviewed=False, logging_enabled=None, admin_accounts_separated=False),
]


# A connection is a declared dependency or integration, not discovered network traffic.
CONNECTION_DATA = [
    ("customer-portal", "customer-database", "application_data", False, False, None, None, True, "The portal reads and updates customer and project records."),
    ("customer-portal", "stripe", "payment_integration", False, False, True, None, True, "The portal sends payment requests through a protected provider integration."),
    ("customer-portal", "hubspot-crm", "crm_integration", False, False, True, None, True, "Customer enquiries and follow-ups are synchronized with the CRM."),
    ("customer-portal", "microsoft-365", "staff_identity", False, False, None, None, True, "Staff identity and business collaboration depend on the productivity tenant."),
    ("customer-portal", "office-network", "staff_access", False, False, None, None, True, "Employees manage portal content from business devices and networks."),
    ("customer-database", "cloud-backup", "backup", False, False, True, None, True, "Database recovery relies on protected cloud backup copies."),
    ("quickbooks", "microsoft-365", "accounting_workflow", False, False, None, None, True, "Finance staff use shared business identity and documents."),
    ("employee-laptops", "microsoft-365", "staff_identity", False, False, None, None, True, "Staff access business email and files from managed endpoints."),
    ("github", "customer-portal", "software_deployment", False, False, True, None, True, "Reviewed code changes are deployed to the customer website."),
    ("managed-it", "microsoft-365", "vendor_support", True, False, None, None, True, "Managed IT can support identity and collaboration settings."),
    ("managed-it", "office-network", "vendor_support", True, False, None, None, True, "Managed IT has remote network support access."),
    ("managed-it", "customer-database", "vendor_support", True, False, None, None, True, "Database support access is available when approved by the owner."),
    ("cloud-backup", "customer-database", "recovery_access", True, False, None, None, True, "The backup provider can access recovery functions for protected records."),
]

BATCH_DATA = {
    "reference": "OPS-2026-041",
    "name": "Customer onboarding queue",
    "workflow_stage": "Customer onboarding",
    "business_unit": "Client services",
    "description": "New customer accounts and service setup in progress.",
    "estimated_value": Decimal("8200.00"),
    "currency_code": "USD",
    "status": "in_progress",
    "notes": "Illustrative workload estimate; not accounting data.",
}

ISSUE_DATA = {
    "title": "Customer request synchronization outage",
    "issue_type": "Third-party integration outage",
    "description": "A CRM synchronization interruption delayed customer follow-up; staff used a manual queue while service was restored.",
    "workflow_stage": "Customer support",
    "direct_loss_amount": Decimal("1250.00"),
    "recovered_value_amount": Decimal("200.00"),
    "extra_costs_amount": Decimal("350.00"),
    "currency_code": "USD",
    "status": "resolved",
}


def seed() -> None:
    initialize_database()
    db = SessionLocal()
    try:
        organization = db.scalar(select(Organization).where(Organization.slug == ORG_SLUG))
        if organization is None:
            organization = Organization(
                id=stable_id("organization:" + ORG_SLUG),
                name="Northstar Digital Services",
                slug=ORG_SLUG,
                city="Austin",
                region="Texas",
                country="United States",
                staff_count=50,
                currency_code="USD",
            )
            db.add(organization)
            db.flush()

        assets = {}
        for data in ASSET_DATA:
            asset = db.scalar(select(Asset).where(
                Asset.organization_id == organization.id,
                Asset.slug == data["slug"],
            ))
            if asset is None:
                asset = Asset(
                    id=stable_id("asset:" + data["slug"]),
                    organization_id=organization.id,
                    **data,
                )
                db.add(asset)
            assets[data["slug"]] = asset
        db.flush()

        for source, target, rel, remote, always_on, approved, mfa, encrypted, notes in CONNECTION_DATA:
            existing = db.scalar(select(Connection).where(
                Connection.source_asset_id == assets[source].id,
                Connection.target_asset_id == assets[target].id,
                Connection.relationship_type == rel,
            ))
            if existing is None:
                db.add(Connection(
                    id=stable_id(f"connection:{source}:{target}:{rel}"),
                    source_asset_id=assets[source].id,
                    target_asset_id=assets[target].id,
                    relationship_type=rel,
                    remote_access=remote,
                    always_on=always_on,
                    approved=approved,
                    mfa_enabled=mfa,
                    encrypted=encrypted,
                    notes=notes,
                ))

        batch_id = stable_id("batch:customer-onboarding-queue")
        batch = db.get(OperationalBatch, batch_id)
        if batch is None:
            batch = OperationalBatch(
                id=batch_id,
                organization_id=organization.id,
                planned_at=datetime.now(timezone.utc) + timedelta(days=1),
                **BATCH_DATA,
            )
            db.add(batch)
            db.flush()

        issue_id = stable_id("issue:customer-order-sync-outage")
        if db.get(OperationalIssue, issue_id) is None:
            db.add(OperationalIssue(
                id=issue_id,
                organization_id=organization.id,
                batch_id=batch.id,
                asset_id=assets["customer-portal"].id,
                occurred_at=datetime.now(timezone.utc) - timedelta(days=4),
                **ISSUE_DATA,
            ))
        db.commit()
        print(
            f"Seeded {organization.name}: {len(ASSET_DATA)} assets, "
            f"{len(CONNECTION_DATA)} connections, and sample business-impact records."
        )
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed()
