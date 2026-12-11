# Copyright 2026 Camptocamp SA
# @author Simone Orsi <simahawk@gmail.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

import importlib.util
from pathlib import Path

from odoo.addons.edi_core_oca.tests.common import EDIBackendCommonTestCase

MIGRATION = Path(__file__).parent.parent / "migrations" / "19.0.2.2.0" / "pre-migration.py"


class EDIDeduplicateObsoleteStatusMigrationTestCase(EDIBackendCommonTestCase):
    """Can be trashed on migration."""

    def test_migration_drops_obsolete_status(self):
        """The removed 'obsolete' state is dropped from the states to check."""
        type_ = self.exchange_type_out
        other = self.exchange_type_in
        self.env.cr.execute(
            "UPDATE edi_exchange_type SET deduplicate_on_exchange_record_status = "
            "'new, obsolete,output_pending' WHERE id = %s",
            (type_.id,),
        )
        self.env.cr.execute(
            "UPDATE edi_exchange_type SET deduplicate_on_exchange_record_status = "
            "'obsolete' WHERE id = %s",
            (other.id,),
        )
        spec = importlib.util.spec_from_file_location("pre_mig", MIGRATION)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.migrate(self.env.cr, "19.0.2.1.0")
        self.env.invalidate_all()
        self.assertEqual(
            type_.sudo().deduplicate_on_exchange_record_status, "new,output_pending"
        )
        self.assertFalse(other.sudo().deduplicate_on_exchange_record_status)
