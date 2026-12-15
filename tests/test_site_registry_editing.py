import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from uzpac.site_registry_editing import (
    RegistryEditError,
    authorize_admin,
    get_admin_token,
    read_registry_for_editor,
    save_site_update,
)
from uzpac.site_registry import crosswalk_legacy_id


ADMIN_TOKEN = "test-registry-editor-token-with-32-chars"


class SiteRegistryEditingTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.registry_path = Path(self.temp_dir.name) / "sites.json"
        self.environment = patch.dict(
            os.environ,
            {"UZPAC_SITE_REGISTRY_FILE": str(self.registry_path)},
            clear=False,
        )
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.addCleanup(self.temp_dir.cleanup)
        self.document, self.revision = read_registry_for_editor()
        self.site = self.document["sites"][0]

    def payload(self, changes=None, site_id=None):
        return {
            "site_id": site_id or self.site["site_id"],
            "changes": changes or {
                "region_id": None,
                "candidate_region_ids": self.site["candidate_region_ids"],
                "classification_status": "needs_review",
                "classification_source": {
                    "type": "curation",
                    "citation_status": "unverified",
                    "reference": "",
                    "url": "",
                    "locator": "",
                    "notes": "",
                },
                "occupation_chronology": {
                    "status": "unresolved",
                    "phases": [],
                },
            },
            "reason": "Correcting the source record after review",
            "editor": "Test editor",
        }

    def test_edit_requires_long_configured_admin_token(self):
        with patch.dict(os.environ, {"UZPAC_REGISTRY_ADMIN_TOKEN": "short"}):
            with self.assertRaisesRegex(RegistryEditError, "at least 32 characters"):
                get_admin_token()

    def test_admin_authorization_checks_token_and_same_origin(self):
        with patch.dict(os.environ, {"UZPAC_REGISTRY_ADMIN_TOKEN": ADMIN_TOKEN}):
            authorize_admin(
                {
                    "Authorization": "Bearer " + ADMIN_TOKEN,
                    "Origin": "https://example.test",
                },
                "example.test",
                require_same_origin=True,
            )
            with self.assertRaises(RegistryEditError):
                authorize_admin(
                    {
                        "Authorization": "Bearer " + ADMIN_TOKEN,
                        "Origin": "https://attacker.test",
                    },
                    "example.test",
                    require_same_origin=True,
                )

    def test_edit_preserves_ids_and_writes_a_revision_snapshot(self):
        result, revision = save_site_update(self.payload(), self.revision)
        self.assertEqual(result["site"]["site_id"], self.site["site_id"])
        self.assertEqual(
            crosswalk_legacy_id(result["site"]["site_id"]),
            crosswalk_legacy_id(self.site["site_id"]),
        )
        self.assertTrue(revision)
        snapshots = list((self.registry_path.parent / "sites.json.revisions").glob("*.json"))
        self.assertEqual(len(snapshots), 1)

    def test_stale_revision_is_rejected_without_overwriting(self):
        with self.assertRaisesRegex(RegistryEditError, "changed since it was loaded") as caught:
            save_site_update(self.payload(), "stale-revision")
        self.assertEqual(caught.exception.status, 412)
        self.assertEqual(len(list((self.registry_path.parent / "sites.json.revisions").glob("*.json"))), 0)

    def test_immutable_site_identity_fields_cannot_be_edited(self):
        changes = self.payload()["changes"]
        changes["name"] = "Different site"
        with self.assertRaisesRegex(RegistryEditError, "Only geographic classification"):
            save_site_update(self.payload(changes), self.revision)

    def test_verified_geography_requires_checked_https_citation(self):
        changes = self.payload()["changes"]
        changes["candidate_region_ids"] = [
            region_id for region_id in changes["candidate_region_ids"]
            if region_id != "fergana_valley"
        ]
        changes.update({
            "region_id": "fergana_valley",
            "classification_status": "verified",
            "classification_source": {
                "citation_status": "verified",
                "reference": "Unlinked citation",
                "url": "",
            },
        })
        with self.assertRaisesRegex(RegistryEditError, "verified HTTPS citation"):
            save_site_update(self.payload(changes), self.revision)

    def test_invalid_bce_year_and_year_zero_are_rejected(self):
        changes = self.payload()["changes"]
        changes["occupation_chronology"] = {
            "status": "needs_review",
            "phases": [{
                "status": "needs_review",
                "date_range": {
                    "convention": "BCE",
                    "start": 0,
                    "end": 1,
                },
            }],
        }
        with self.assertRaisesRegex(RegistryEditError, "no historical year zero"):
            save_site_update(self.payload(changes), self.revision)


if __name__ == "__main__":
    unittest.main()
