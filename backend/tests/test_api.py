import asyncio
from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
import unittest
from uuid import uuid4
from unittest.mock import patch

from httpx import ASGITransport, AsyncClient
from sqlalchemy.exc import IntegrityError

from app.database import get_db
from app.main import app
from app.models import Asset, Connection, Organization, OperationalBatch, OperationalIssue, RiskFinding
from app.rules_engine import RuleResult
class ScalarRows:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows


class FakeSession:
    def __init__(self):
        self.organization = SimpleNamespace(
            id=uuid4(),
            name="Northstar Digital Services",
            slug="northstar-digital-services",
        )
        self.asset = SimpleNamespace(
            id=uuid4(),
            organization_id=self.organization.id,
            slug="customer-database",
            name="Customer database",
            category="Database",
            brand_slug=None,
            logo_url=None,
            purpose="Stores customer records.",
            owner="Product lead",
            business_consequence="Service delivery may be delayed.",
            zone="Cloud & SaaS",
            criticality=5,
            internet_exposed=False,
            remote_vendor_access=False,
            vendor_access_mode="none",
            mfa_enabled=True,
            backups_tested=True,
            access_reviewed=True,
            logging_enabled=True,
            admin_accounts_separated=True,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        self.source_asset = SimpleNamespace(
            id=uuid4(),
            organization_id=self.organization.id,
        )
        self.connection = SimpleNamespace(
            id=uuid4(),
            source_asset_id=self.source_asset.id,
            target_asset_id=self.asset.id,
            relationship_type="application_data",
            remote_access=False,
            always_on=False,
            approved=True,
            mfa_enabled=True,
            encrypted=True,
            notes="Declared integration.",
            created_at=datetime.now(timezone.utc),
        )
        self.batches = [
            SimpleNamespace(currency_code="USD"),
            SimpleNamespace(currency_code="EUR"),
        ]
        self.issues = [
            SimpleNamespace(
                currency_code="USD",
                direct_loss_amount=Decimal("500.00"),
                recovered_value_amount=Decimal("100.00"),
                extra_costs_amount=Decimal("50.00"),
                status="open",
            ),
            SimpleNamespace(
                currency_code="EUR",
                direct_loss_amount=Decimal("900.00"),
                recovered_value_amount=Decimal("100.00"),
                extra_costs_amount=Decimal("20.00"),
                status="resolved",
            ),
        ]
        self.added = []
        self.organization_lock_count = 0
        self.writes_after_organization_lock = []
        self.rollback_count = 0

    def get(self, model, _identifier):
        if model is Organization:
            return self.organization
        if model is Asset:
            return next(
                (asset for asset in (self.asset, self.source_asset) if asset.id == _identifier),
                None,
            )
        return None

    def scalars(self, statement):
        model = statement.column_descriptions[0]["entity"]
        rows = {
            Asset: [self.asset, self.source_asset] if statement._where_criteria else [self.asset],
            Connection: [self.connection],
            Organization: [self.organization],
            OperationalBatch: self.batches,
            OperationalIssue: self.issues,
            RiskFinding: [
                row for row in self.added
                if isinstance(row, RiskFinding) and row.status == "open"
            ],
        }
        return ScalarRows(rows.get(model, []))

    def scalar(self, _statement):
        model = _statement.column_descriptions[0]["entity"]
        if model is Organization:
            if _statement._for_update_arg is None:
                raise AssertionError("Organization writes must be locked before recalculation")
            self.organization_lock_count += 1
            return self.organization
        return None

    def add(self, row):
        if isinstance(row, (Asset, Connection)):
            self.writes_after_organization_lock.append(self.organization_lock_count > 0)
        self.added.append(row)

    def flush(self):
        for row in self.added:
            if isinstance(row, RiskFinding):
                row.id = getattr(row, "id", None) or uuid4()
                row.evaluated_at = getattr(row, "evaluated_at", None) or datetime.now(timezone.utc)

    def commit(self):
        pass

    def rollback(self):
        self.rollback_count += 1

    def refresh(self, row):
        row.id = getattr(row, "id", None) or uuid4()
        row.created_at = getattr(row, "created_at", None) or datetime.now(timezone.utc)
        row.updated_at = getattr(row, "updated_at", None) or datetime.now(timezone.utc)

    def close(self):
        pass


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.db = FakeSession()
        app.dependency_overrides[get_db] = lambda: self.db

    def tearDown(self):
        app.dependency_overrides.clear()

    def request(self, method, path, **kwargs):
        async def send():
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                return await client.request(method, path, **kwargs)

        return asyncio.run(send())

    def test_health_endpoint(self):
        response = self.request("GET", "/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_frontend_origin_is_allowed_by_cors(self):
        response = self.request(
            "OPTIONS",
            "/api/assets",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["access-control-allow-origin"], "http://localhost:3000")

    def test_list_and_create_assets_with_a_flexible_zone(self):
        self.assertEqual(self.request("GET", "/api/assets").status_code, 200)
        with patch("app.main.evaluate_risks", return_value=[]) as evaluate:
            response = self.request("POST", "/api/assets", json={
                "organization_id": str(self.db.organization.id),
                "slug": "billing",
                "name": "Billing SaaS",
                "zone": "Vendors & Integrations",
                "criticality": 3,
            })
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["zone"], "Vendors & Integrations")
        self.assertEqual(self.db.writes_after_organization_lock, [True])
        evaluate.assert_called_once()

    def test_asset_slug_conflict_is_reported_as_conflict(self):
        error = IntegrityError(
            "insert",
            {},
            SimpleNamespace(diag=SimpleNamespace(constraint_name="uq_asset_org_slug")),
        )
        with patch.object(self.db, "flush", side_effect=error):
            response = self.request("POST", "/api/assets", json={
                "organization_id": str(self.db.organization.id),
                "slug": "duplicate",
                "name": "Duplicate resource",
                "zone": "Cloud & SaaS",
            })
        self.assertEqual(response.status_code, 409)

    def test_finding_conflict_is_not_reported_as_asset_slug_conflict(self):
        error = IntegrityError(
            "insert",
            {},
            SimpleNamespace(diag=SimpleNamespace(constraint_name="uq_finding_org_rule_subject")),
        )
        with patch("app.main._recalculate_findings", side_effect=error):
            with self.assertRaises(IntegrityError):
                self.request("POST", "/api/assets", json={
                    "organization_id": str(self.db.organization.id),
                    "slug": "new-resource",
                    "name": "New resource",
                    "zone": "Cloud & SaaS",
                })
        self.assertEqual(self.db.rollback_count, 1)

    def test_list_connections(self):
        response = self.request("GET", "/api/connections")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()[0]["relationship_type"], "application_data")

    def test_create_connection_recalculates_findings(self):
        with patch("app.main.evaluate_risks", return_value=[]) as evaluate:
            response = self.request("POST", "/api/connections", json={
                "source_asset_id": str(self.db.source_asset.id),
                "target_asset_id": str(self.db.asset.id),
                "relationship_type": "vendor_support",
                "remote_access": True,
            })
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["relationship_type"], "vendor_support")
        self.assertEqual(self.db.writes_after_organization_lock, [True])
        evaluate.assert_called_once()

    def test_findings_response_omits_internal_framework_mappings(self):
        result = RuleResult(
            rule_key="asset_owner_not_recorded",
            subject_key=str(self.db.asset.id),
            asset_id=self.db.asset.id,
            connection_id=None,
            title="Owner needed",
            rationale="No owner is recorded.",
            recommendation="Assign an owner.",
            score=38,
            priority="Keep an eye on it",
            framework_mappings={"nist_csf_2_0": ["GV.RR-02"]},
        )
        with patch("app.main.evaluate_risks", return_value=[result]):
            response = self.request("GET", "/api/findings")
        self.assertEqual(response.status_code, 200, response.text)
        finding = response.json()[0]
        self.assertEqual(finding["priority"], "Keep an eye on it")
        self.assertNotIn("framework_mappings", finding)

    def test_operations_summary_keeps_currencies_separate(self):
        response = self.request("GET", "/api/operations/summary")
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertEqual(data["batch_count"], 2)
        self.assertEqual(data["issue_count"], 2)
        self.assertEqual(data["open_issue_count"], 1)
        by_currency = {item["currency_code"]: item for item in data["by_currency"]}
        self.assertEqual(by_currency["USD"]["estimated_total_impact_amount"], "450.00")
        self.assertEqual(by_currency["EUR"]["estimated_total_impact_amount"], "820.00")


if __name__ == "__main__":
    unittest.main()
