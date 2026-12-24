import unittest

from app.models import SecurityDocChunk
from app.seed import ASSET_DATA, BATCH_DATA, CONNECTION_DATA, ISSUE_DATA, ORG_SLUG


class SeedTests(unittest.TestCase):
    def test_seed_is_a_generic_fifty_person_smb_inventory(self):
        self.assertEqual(ORG_SLUG, "northstar-digital-services")
        names = {asset["name"] for asset in ASSET_DATA}
        self.assertTrue({
            "Microsoft 365",
            "Customer portal & website",
            "Customer & project database",
            "Stripe payments",
            "QuickBooks Online",
            "Employee laptops",
        }.issubset(names))
        self.assertIn("Cloud & SaaS", {asset["zone"] for asset in ASSET_DATA})
        self.assertIn("Endpoints & Devices", {asset["zone"] for asset in ASSET_DATA})
        self.assertIn("Vendors & Integrations", {asset["zone"] for asset in ASSET_DATA})
        self.assertTrue(all(asset["purpose"] and asset["business_consequence"] for asset in ASSET_DATA))

    def test_all_seed_connections_reference_known_assets(self):
        asset_slugs = {asset["slug"] for asset in ASSET_DATA}
        references = {slug for connection in CONNECTION_DATA for slug in connection[:2]}
        self.assertTrue(references.issubset(asset_slugs))
        self.assertTrue(any(connection[3] for connection in CONNECTION_DATA))

    def test_seed_includes_generic_workload_and_disruption_costs(self):
        self.assertEqual(BATCH_DATA["workflow_stage"], "Customer onboarding")
        self.assertEqual(ISSUE_DATA["workflow_stage"], "Customer support")
        self.assertEqual(ISSUE_DATA["direct_loss_amount"], 1250)
        self.assertEqual(ISSUE_DATA["recovered_value_amount"], 200)
        self.assertEqual(ISSUE_DATA["extra_costs_amount"], 350)
        self.assertEqual(ISSUE_DATA["currency_code"], "USD")

    def test_security_document_embedding_column_has_768_dimensions(self):
        self.assertEqual(SecurityDocChunk.__table__.c.embedding.type.dim, 768)


if __name__ == "__main__":
    unittest.main()
