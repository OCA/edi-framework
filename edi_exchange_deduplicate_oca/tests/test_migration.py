# Copyright 2026 Camptocamp SA
# @author Simone Orsi <simahawk@gmail.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

from odoo.modules.migration import load_script

from odoo.addons.edi_core_oca.tests.common import EDIBackendCommonTestCase

MIGRATIONS = "edi_exchange_deduplicate_oca/migrations"
POST_MIGRATION = f"{MIGRATIONS}/19.0.2.3.0/post-migration.py"
PRE_MIGRATION = f"{MIGRATIONS}/19.0.2.2.0/pre-migration.py"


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
        module = load_script(POST_MIGRATION, "post_mig")
        module.migrate(self.env.cr, "19.0.2.2.0")
        self.env.invalidate_all()
        self.assertTrue(flagged.deduplicated)
        self.assertFalse(other.deduplicated)

    def test_migration_skips_databases_before_2_2_0(self):
        """Nothing is guessed when coming from before 19.0.2.2.0."""
        self.exchange_type_out.deduplicate_on_exchange = True
        record = self._create_cancelled(self.exchange_type_out)
        self.env.flush_all()
        load_script(POST_MIGRATION, "post_mig").migrate(self.env.cr, "19.0.2.1.0")
        self.env.invalidate_all()
        self.assertFalse(record.deduplicated)

    def test_pre_migration_flags_obsolete_records(self):
        """The former obsolete records are cancelled and flagged."""
        record = self._create_cancelled(self.exchange_type_in)
        other = self._create_cancelled(self.exchange_type_in)
        self.env.flush_all()
        self.env.cr.execute(
            "UPDATE edi_exchange_record SET edi_exchange_state = 'obsolete' "
            "WHERE id = %s",
            (record.id,),
        )
        # Call the undecorated function: the openupgrade decorator logs an error
        # when not called by Odoo's migration machinery, and the CI fails on it.
        module = load_script(PRE_MIGRATION, "pre_mig")
        module.migrate.__wrapped__(self.env, "19.0.2.1.0")
        self.env.invalidate_all()
        self.assertEqual(record.edi_exchange_state, "cancelled")
        self.assertTrue(record.deduplicated)
        self.assertFalse(other.deduplicated)
