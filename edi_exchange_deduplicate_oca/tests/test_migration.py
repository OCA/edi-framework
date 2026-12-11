# Copyright 2026 Camptocamp SA
# @author Simone Orsi <simahawk@gmail.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

import importlib.util
from pathlib import Path

from odoo.addons.edi_core_oca.tests.common import EDIBackendCommonTestCase

MIGRATION = (
    Path(__file__).parent.parent / "migrations" / "19.0.2.3.0" / "post-migration.py"
)


class EDIDeduplicateMigrationTestCase(EDIBackendCommonTestCase):
    """Can be trashed on migration."""

    def _create_cancelled(self, exchange_type):
        """Create a cancelled record of the given type."""
        record = self.backend.create_record(
            exchange_type.code,
            {"model": self.partner._name, "res_id": self.partner.id},
        )
        record.edi_exchange_state = "cancelled"
        return record

    def test_migration_flags_deduplicating_types_only(self):
        """Cancelled records are flagged only for types deduplicating on exchange."""
        self.exchange_type_out.deduplicate_on_exchange = True
        self.exchange_type_in.deduplicate_on_exchange = False
        flagged = self._create_cancelled(self.exchange_type_out)
        other = self._create_cancelled(self.exchange_type_in)
        self.env.flush_all()
        spec = importlib.util.spec_from_file_location("post_mig", MIGRATION)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.migrate(self.env.cr, "19.0.2.2.0")
        self.env.invalidate_all()
        self.assertTrue(flagged.deduplicated)
        self.assertFalse(other.deduplicated)
