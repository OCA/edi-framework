# Copyright 2024 Camptocamp SA
# @author Silvio Gregorini <silvio.gregorini@camptocamp.com>
# @author Ricardo Almeida Soares <ricardo.almeidasoares@camptocamp.com>
# @author Simone Orsi <simahawk@gmail.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

from odoo.tools import mute_logger

from odoo.addons.edi_core_oca.tests.test_edi_backend_cron import EDIBackendTestCronCase

LOGGERS = ("odoo.addons.edi_core_oca.models.edi_backend", "odoo.addons.queue_job.delay")


class EDIBackendTestCronDeduplicationCase(EDIBackendTestCronCase):
    @mute_logger(*LOGGERS)
    def test_exchange_delete_obsolete_records(self):
        """Records cancelled by deduplication are deleted, the sent one is kept."""
        self.exchange_type_out.write(
            {
                "exchange_file_auto_generate": True,
                "deduplicate_on_send": True,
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
        self.backend._delete_obsolete_records()
        for record in records:
            self.assertFalse(record.exists())
        self.assertTrue(record1_3.exists())

    def _create_cancelled(self, deduplicated, exchange_type=None):
        """Create a cancelled record, flagged or not as deduplicated."""
        exchange_type = exchange_type or self.exchange_type_out
        record = self.backend.create_record(
            exchange_type.code,
            {"model": self.partner._name, "res_id": self.partner.id},
        )
        record.write({"edi_exchange_state": "cancelled", "deduplicated": deduplicated})
        return record

    def test_delete_keeps_manually_cancelled(self):
        """Cancelled records not flagged as deduplicated are never deleted."""
        self.exchange_type_out.delete_obsolete_records = True
        dedup = self._create_cancelled(True)
        manual = self._create_cancelled(False)
        self.backend._delete_obsolete_records()
        self.assertFalse(dedup.exists())
        self.assertTrue(manual.exists())

    def test_delete_keeps_unflagged_type(self):
        """Records of types without the delete flag are kept."""
        self.exchange_type_out.delete_obsolete_records = False
        dedup = self._create_cancelled(True)
        self.backend._delete_obsolete_records()
        self.assertTrue(dedup.exists())
