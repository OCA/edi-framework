# Copyright 2026 Camptocamp SA
# @author Simone Orsi <simahawk@gmail.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

from odoo.modules.migration import load_script

from odoo.addons.edi_core_oca.tests.common import EDIBackendCommonTestCase

MIGRATION = "edi_exchange_deduplicate_oca/migrations/19.0.2.2.0/pre-migration.py"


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
        # Call the undecorated function: the openupgrade decorator logs an error
        # when not called by Odoo's migration machinery, and the CI fails on it.
        module = load_script(MIGRATION, "pre_mig")
        module.migrate.__wrapped__(self.env, "19.0.2.1.0")
        self.env.invalidate_all()
        self.assertEqual(
            type_.sudo().deduplicate_on_exchange_record_status, "new,output_pending"
        )
        self.assertFalse(other.sudo().deduplicate_on_exchange_record_status)
