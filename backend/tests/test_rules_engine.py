from datetime import datetime, timezone
from types import SimpleNamespace
import unittest
from uuid import uuid4

from pydantic import ValidationError

from app.rules_engine import evaluate_risks
from app.schemas import (
    AssetCreate,
    ConnectionCreate,
    FindingRead,
    OperationalBatchCreate,
    OperationalIssueCreate,
    OrganizationCreate,
    RiskFindingInternal,
    SecurityDocChunkCreate,
)


def asset(**overrides):
    values = dict(
        id=uuid4(),
        name="Customer database",
        zone="Cloud & SaaS",
        criticality=5,
        internet_exposed=False,
        owner="Product lead",
        mfa_enabled=True,
        backups_tested=True,
        logging_enabled=True,
        access_reviewed=True,
        admin_accounts_separated=True,
    )
    values.update(overrides)
    return SimpleNamespace(**values)


class RulesEngineTests(unittest.TestCase):
    def test_internet_exposed_critical_asset_gets_act_now_and_internal_mappings(self):
        finding = evaluate_risks([asset(internet_exposed=True)], [])[0]
        self.assertEqual(finding.priority, "Act now")
        self.assertEqual(finding.rule_key, "internet_exposed_critical_asset")
        self.assertIn("cis_controls_v8", finding.framework_mappings)

    def test_third_party_remote_access_without_controls_is_prioritized(self):
        target = asset(zone="Cloud & SaaS", internet_exposed=False)
        connection = SimpleNamespace(
            id=uuid4(),
            source_asset_id=uuid4(),
            target_asset_id=target.id,
            remote_access=True,
            always_on=True,
            approved=False,
            mfa_enabled=False,
        )
        finding = evaluate_risks([target], [connection])[0]
        self.assertEqual(finding.rule_key, "third_party_remote_access_controls")
        self.assertEqual(finding.priority, "Act now")

    def test_unverified_backup_for_critical_asset_gets_plan_a_fix(self):
        finding = evaluate_risks([asset(backups_tested=None)], [])[0]
        self.assertEqual(finding.rule_key, "critical_asset_backup_not_tested")
        self.assertEqual(finding.priority, "Plan a fix")

    def test_findings_sort_from_highest_score_first(self):
        findings = evaluate_risks(
            [asset(internet_exposed=True, mfa_enabled=False, logging_enabled=False)],
            [],
        )
        self.assertEqual(
            [row.score for row in findings],
            sorted((row.score for row in findings), reverse=True),
        )

    def test_engine_uses_all_five_plain_language_priority_buckets(self):
        samples = [
            asset(internet_exposed=True),
            asset(internet_exposed=True, mfa_enabled=False),
            asset(backups_tested=False),
            asset(owner=""),
            asset(criticality=1, owner=""),
        ]
        priorities = {
            finding.priority for finding in evaluate_risks(samples, [])
        }
        self.assertEqual(priorities, {
            "Act now", "Next up", "Plan a fix", "Keep an eye on it", "Good to know",
        })

    def test_asset_schema_accepts_flexible_zones_and_requires_https_logo(self):
        values = {
            "organization_id": uuid4(),
            "slug": "example",
            "name": "Example asset",
            "zone": "Vendors & Integrations",
        }
        with self.assertRaises(ValidationError):
            AssetCreate.model_validate({**values, "logo_url": "http://example.com/logo.png"})
        self.assertEqual(
            AssetCreate.model_validate(values).zone,
            "Vendors & Integrations",
        )

    def test_financial_schema_rejects_negative_amounts(self):
        values = {
            "organization_id": uuid4(),
            "title": "Service interruption",
            "workflow_stage": "Customer support",
        }
        with self.assertRaises(ValidationError):
            OperationalIssueCreate.model_validate({**values, "direct_loss_amount": "-1"})

    def test_security_document_schema_requires_768_dimensions(self):
        with self.assertRaises(ValidationError):
            SecurityDocChunkCreate(
                source_key="example",
                content="example",
                embedding=[0.1] * 767,
            )
        chunk = SecurityDocChunkCreate(
            source_key="example",
            content="example",
            metadata_json={"category": "account security"},
            embedding=[0.1] * 768,
        )
        self.assertEqual(len(chunk.embedding), 768)

    def test_schemas_cover_all_database_entities_and_hide_frameworks_publicly(self):
        organization = OrganizationCreate(name="Example", slug="example", currency_code="CAD")
        connection = ConnectionCreate(
            source_asset_id=uuid4(),
            target_asset_id=uuid4(),
            relationship_type="crm_integration",
        )
        batch = OperationalBatchCreate(
            organization_id=uuid4(),
            reference="OPS-1",
            name="Customer onboarding",
            workflow_stage="Client services",
            currency_code="CAD",
        )
        internal = RiskFindingInternal(
            id=uuid4(),
            organization_id=uuid4(),
            asset_id=None,
            connection_id=None,
            rule_key="asset_owner_not_recorded",
            subject_key="asset-1",
            title="Owner needed",
            rationale="No owner recorded.",
            recommendation="Assign an owner.",
            score=38,
            priority="Keep an eye on it",
            framework_mappings={"nist_csf_2_0": ["GV.RR-02"]},
            status="open",
            evaluated_at=datetime.now(timezone.utc),
        )
        public = FindingRead.model_validate(internal)
        self.assertEqual(organization.currency_code, "CAD")
        self.assertEqual(connection.relationship_type, "crm_integration")
        self.assertEqual(batch.workflow_stage, "Client services")
        self.assertNotIn("framework_mappings", public.model_dump())


if __name__ == "__main__":
    unittest.main()
