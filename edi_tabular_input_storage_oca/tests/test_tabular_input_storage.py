# Copyright 2026 Quartile (https://www.quartile.co)
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

import io
from unittest.mock import patch

import openpyxl

from odoo.addons.edi_tabular_input_oca.tests.common import HANDLER, TabularInputCase

PENDING, DONE, ERROR = (
    f"/tabular_test/{name}" for name in ("pending", "done", "error")
)


class TestTabularInputStorage(TabularInputCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.storage = cls.env["fs.storage"].create(
            {"name": "Tabular test", "code": "tabular_test", "protocol": "memory"}
        )
        cls.backend.write(
            {
                "storage_id": cls.storage.id,
                "input_dir_pending": PENDING,
                "input_dir_done": DONE,
                "input_dir_error": ERROR,
            }
        )
        cls.exc_type.write(
            {
                "receive_model_id": cls.env.ref(
                    "edi_storage_oca.model_edi_oca_storage_handler"
                ).id,
                "exchange_filename_pattern": r".*\.csv",
                "process_model_id": cls.env["ir.model"]._get(HANDLER).id,
            }
        )
        cls.fs = cls.storage.fs
        cls.fs.makedirs(PENDING, exist_ok=True)
        cls.addClassCleanup(cls.fs.rm, "/tabular_test", recursive=True)

    def _scan(self, content=None, name="in.csv"):
        if isinstance(content, str):
            content = content.encode()
        if content:
            self.fs.pipe_file(f"{PENDING}/{name}", content)
        self.backend._storage_check_pending_input()
        records = self.env["edi.exchange.record"].search(
            [("type_id", "=", self.exc_type.id), ("parent_id", "=", False)]
        )
        # Once to receive and split the files, once to process their documents.
        for _step in range(2):
            self.backend._check_input_exchange_sync()
        self.env["edi.exchange.record"]._cron_split_conclude()
        # The files are written once the transaction is committed.
        self.env.flush_all()
        self.env.cr.postcommit.run()
        return records

    def test_documents_in_error_are_filed_and_a_resent_file_taken_in(self):
        record = self._scan("doc,name\nA,a1\nB,bad\n")
        self.assertEqual(record.split_state, "partial")
        self.assertEqual(self.fs.cat_file(f"{ERROR}/in.csv"), b"doc,name\r\nB,bad\r\n")
        # Still there as it was: not a resent file, whatever became of it.
        self.assertEqual(self._scan(), record)
        # Corrected and resent: taken in, once.
        records = self._scan("doc,name\nB,b1\n")
        self.assertEqual(len(records), 2)
        self.assertEqual(len(self._scan()), 2)

    def test_file_resent_meanwhile_is_left_to_its_own_exchange(self):
        record = self._scan("doc,name\nA,a1\nB,bad\n")
        records = self._scan("doc,name\nB,b1\n")
        # What is filed under the name is the newer one's to decide.
        record._on_split_concluded()
        self.env.cr.postcommit.run()
        self.assertFalse(self.fs.exists(f"{ERROR}/in.csv"))
        # The first is not to move a file that is no longer its own.
        self.fs.pipe_file(f"{PENDING}/in.csv", b"doc,name\nB,b1\n")
        self.backend._storage_on_edi_exchange_done(record)
        self.env.cr.postcommit.run()
        self.assertTrue(self.fs.exists(f"{PENDING}/in.csv"))
        self.backend._storage_on_edi_exchange_done(records - record)
        self.env.cr.postcommit.run()
        self.assertFalse(self.fs.exists(f"{PENDING}/in.csv"))
        self.assertTrue(self.fs.exists(f"{DONE}/in.csv"))

    def test_other_exchange_types_are_left_to_the_framework(self):
        # To it, a name already received is not a file to take in again.
        self.exc_type.process_model_id = self.env.ref(
            "edi_core_oca.model_edi_oca_handler_process"
        )
        self._scan("doc,name\nA,a1\n")
        self.assertEqual(len(self._scan("doc,name\nA,a2\n")), 1)

    def test_documents_in_error_of_an_excel_file_are_filed_as_excel(self):
        self.exc_type.exchange_filename_pattern = r".*\.xlsx"
        rows = [["doc", "name"], ["A", "a1"], ["B", "bad"]]
        workbook = openpyxl.Workbook()
        for row in rows:
            workbook.active.append(row)
        stream = io.BytesIO()
        workbook.save(stream)
        self._scan(stream.getvalue(), name="in.xlsx")
        filed = openpyxl.load_workbook(
            io.BytesIO(self.fs.cat_file(f"{ERROR}/in.xlsx"))
        ).active
        self.assertEqual(
            list(filed.iter_rows(values_only=True)), [("doc", "name"), ("B", "bad")]
        )

    def test_file_of_the_documents_in_error_follows_a_retry(self):
        record = self._scan("doc,name\nB,bad\n")
        self.assertTrue(self.fs.exists(f"{ERROR}/in.csv"))
        document = record._split_documents()
        document._set_file_content('[{"doc": "B", "name": "b1"}]')
        document.action_retry()
        self._scan()
        self.assertEqual(record.split_state, "done")
        self.assertFalse(self.fs.exists(f"{ERROR}/in.csv"))

    def test_file_that_could_not_be_split_is_done_once_retried(self):
        self.exc_type.tabular_split_column = "ref"
        record = self._scan("doc,name\nA,a1\n")
        self.backend._storage_on_edi_exchange_error(record)
        self.env.cr.postcommit.run()
        self.assertTrue(self.fs.exists(f"{ERROR}/in.csv"))
        self.exc_type.tabular_split_column = "doc"
        record.action_retry()
        self._scan()
        self.backend._storage_on_edi_exchange_done(record)
        self.env.cr.postcommit.run()
        self.assertEqual(record.split_state, "done")
        self.assertTrue(self.fs.exists(f"{DONE}/in.csv"))

    def test_rejected_rows_are_filed_again_after_a_storage_failure(self):
        # The file is reopened through a cursor of its own.
        self.registry_enter_test_mode()
        target = "odoo.addons.edi_storage_oca.utils.add_file"
        with patch(target, side_effect=OSError("down")), self.assertLogs(level="ERROR"):
            record = self._scan("doc,name\nB,bad\n")
        record.invalidate_recordset(["split_concluded"])
        self.assertFalse(record.split_concluded)
        self._scan()
        self.assertTrue(record.split_concluded)
        self.assertTrue(self.fs.exists(f"{ERROR}/in.csv"))
