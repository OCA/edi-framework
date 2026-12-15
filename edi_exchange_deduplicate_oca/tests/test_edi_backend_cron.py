# Copyright 2024 Camptocamp
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

from odoo.tools import mute_logger

from odoo.addons.edi_core_oca.tests.test_edi_backend_cron import EDIBackendTestCronCase

LOGGERS = ("odoo.addons.edi_core_oca.models.edi_backend", "odoo.addons.queue_job.delay")


class EDIBackendTestCronDeduplicationCase(EDIBackendTestCronCase):
    @mute_logger(*LOGGERS)
    def test_exchange_delete_obsolete_records(self):
        self.exchange_type_out.write(
            {
                "exchange_file_auto_generate": True,
                "deduplicate_on_exchange": True,
                "delete_obsolete_records": True,
            }
        )
        record1_1 = self.backend.create_record(
            "test_csv_output", {"model": self.partner._name, "res_id": self.partner.id}
        )
        record1_2 = self.backend.create_record(
            "test_csv_output", {"model": self.partner._name, "res_id": self.partner.id}
        )
        record1_3 = self.backend.create_record(
            "test_csv_output", {"model": self.partner._name, "res_id": self.partner.id}
        )
        # all the older records should have been obsolete by record1_3
        records = self.record1 + record1_1 + record1_2
        self.backend._check_output_exchange_sync()
        for record in records:
            self.assertEqual(record.edi_exchange_state, "cancelled")
        self.assertEqual(record1_3.edi_exchange_state, "output_sent")
        with self.enter_registry_test_mode():
            self.env.ref("base.autovacuum_job").method_direct_trigger()
        for record in records:
            self.assertFalse(record.exists())
        self.assertTrue(record1_3.exists())

    @mute_logger(*LOGGERS)
    def test_exchange_keep_obsolete_records(self):
        self.exchange_type_out.write(
            {
                "exchange_file_auto_generate": True,
                "deduplicate_on_exchange": True,
                "delete_obsolete_records": False,
            }
        )
        self.backend.create_record(
            "test_csv_output", {"model": self.partner._name, "res_id": self.partner.id}
        )
        self.assertEqual(self.record1.edi_exchange_state, "cancelled")
        with self.enter_registry_test_mode():
            self.env.ref("base.autovacuum_job").method_direct_trigger()
        self.assertTrue(self.record1.exists())

    def test_delete_keeps_manually_cancelled(self):
        """Cancelled records not flagged as deduplicated are never deleted."""
        self.exchange_type_out.delete_obsolete_records = True
        records = self.env["edi.exchange.record"]
        for deduplicated in (True, False):
            record = self.backend.create_record(
                "test_csv_output",
                {"model": self.partner._name, "res_id": self.partner.id},
            )
            record.write(
                {"edi_exchange_state": "cancelled", "deduplicated": deduplicated}
            )
            records |= record
        dedup, manual = records
        with self.enter_registry_test_mode():
            self.env.ref("base.autovacuum_job").method_direct_trigger()
        self.assertFalse(dedup.exists())
        self.assertTrue(manual.exists())
