# Copyright 2026 Quartile (https://www.quartile.co)
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

import datetime
import io

import openpyxl

from odoo import Command
from odoo.exceptions import ValidationError
from odoo.tools import mute_logger

from .common import TabularInputCase


class TestTabularInput(TabularInputCase):
    def test_documents_are_processed_one_by_one(self):
        # A document in error must not keep its rows, nor stop the others.
        record = self._file("doc,name\nA,a1\nB,b1\nB,bad\nA,a2\nC,crash\nD,twice\n")
        self._process(record)
        self.assertEqual(record.edi_exchange_state, "input_processed")
        documents = record._split_documents()
        self.assertEqual(documents.mapped("split_key"), ["A", "B", "C", "D"])
        self.assertEqual(record.split_state, "pending")
        self._process(documents[:2])
        self.assertEqual(self._partners("A").mapped("name"), ["a1", "a2"])
        self.assertFalse(self._partners("B"))
        self.assertEqual(documents[1].edi_exchange_state, "input_processed_error")
        self.assertEqual(documents[1].exchange_error, "B: bad name")
        self.assertEqual(record.split_state, "pending")
        # A document that crashes is in error too, whatever runs it.
        with mute_logger("odoo.sql_db"):
            self._process(documents[2:])
        self.assertIn("ZeroDivisionError", documents[2].exchange_error)
        self.assertIn("UniqueViolation", documents[3].exchange_error)
        self.assertFalse(self._partners("C") | self._partners("D"))
        self.assertEqual(record.split_state, "partial")
        self.env["edi.exchange.record"]._cron_split_conclude()
        self.assertTrue(record.split_concluded)
        # A document processed again as it is reopens its file.
        documents[1].action_exchange_process()
        self.assertFalse(record.split_concluded)
        self.env["edi.exchange.record"]._cron_split_conclude()
        self.assertTrue(record.split_concluded)
        # So does one that is retried.
        documents[1].action_retry()
        self.assertFalse(record.split_concluded)
        self.assertEqual(record.split_state, "pending")
        # A document cancelled no longer holds its file back.
        documents[1].edi_exchange_state = "cancelled"
        self.env["edi.exchange.record"]._cron_split_conclude()
        self.assertTrue(record.split_concluded)

    def test_rows_in_error_keep_the_order_of_the_file(self):
        # By document as each first appears, its rows together; not the framework's
        # order, latest exchanged first, read from the database.
        record = self._file("doc,name\nA,bad\nB,b1\nC,bad\nA,a2\n")
        self._process(record)
        self._process(record._split_documents())
        record.invalidate_recordset(["related_exchange_ids"])
        self.assertEqual(
            [(row["doc"], row["name"]) for row in record._split_error_rows()],
            [("A", "bad"), ("A", "a2"), ("C", "bad")],
        )

    def test_documents_are_named_by_their_column_or_their_row(self):
        # A row without a document is one of its own.
        record = self._file("doc,name\nA,a1\n,lost\nA,a2\n")
        self._process(record)
        self.assertEqual(record._split_documents().mapped("split_key"), ["A", "?3"])
        # So is every row when there is no column to split by.
        self.exc_type.tabular_split_column = False
        record = self._file("doc,name\nA,a1\n\nA,a2\n")
        self._process(record)
        self.assertEqual(record._split_documents().mapped("split_key"), ["2", "4"])

    def test_file_that_cannot_be_split_is_in_error(self):
        record = self._file("name\na1\n")
        self._process(record)
        self.assertEqual(record.edi_exchange_state, "input_processed_error")
        self.assertIn("doc", record.exchange_error)
        self.assertFalse(record.related_exchange_ids)
        # Nor one with rows wider than its header.
        record = self._file("doc,name\nA,a1,more\n")
        self._process(record)
        self.assertEqual(record.edi_exchange_state, "input_processed_error")
        self.assertFalse(record.related_exchange_ids)
        # Nor one read by position that has more columns than agreed.
        self.exc_type.write(
            {
                "tabular_has_header": False,
                "tabular_column_ids": [
                    Command.create({"name": "doc"}),
                    Command.create({"name": "name"}),
                ],
            }
        )
        record = self._file("A,a1,more\n")
        self._process(record)
        self.assertEqual(record.edi_exchange_state, "input_processed_error")
        self.assertFalse(record.related_exchange_ids)

    def test_columns_name_and_type_the_values(self):
        # Read by header from Excel, by position from a file without header.
        self.exc_type.tabular_column_ids = [
            Command.create({"name": "doc", "header": "Document", "required": True}),
            Command.create({"name": "name", "header": "Name"}),
            Command.create({"name": "qty", "header": "Qty", "value_type": "integer"}),
        ]
        workbook = openpyxl.Workbook()
        rows = (["Qty", "Document", "Name"], [2, "A", "a1"], [], ["x", "B", "b1"])
        for row in rows:
            workbook.active.append(row)
        stream = io.BytesIO()
        workbook.save(stream)
        record = self._file(stream.getvalue(), name="in.xlsx")
        self._process(record)
        documents = record._split_documents()
        self._process(documents)
        self.assertEqual(self._partners("A").name, "a1")
        self.assertEqual(documents[1].edi_exchange_state, "input_processed_error")
        # The row of the file, empty ones counted, not that of the document.
        self.assertIn("Row 4, qty: x is not accepted", documents[1].exchange_error)
        self.exc_type.tabular_column_ids.header = False
        self.exc_type.tabular_has_header = False
        record = self._file("P,p1,3\n")
        self._process(record)
        self._process(record._split_documents())
        self.assertEqual(self._partners("P").name, "p1")
        with self.assertRaises(ValidationError):
            self.exc_type.tabular_column_ids = [
                Command.update(
                    self.exc_type.tabular_column_ids[0].id, {"header": "Document"}
                )
            ]

    def test_values_not_of_their_type_reject_their_document(self):
        self.exc_type.tabular_column_ids = [
            Command.create({"name": "doc", "header": "Document", "required": True}),
            Command.create({"name": "name", "header": "Name"}),
            Command.create({"name": "day", "header": "Day", "value_type": "date"}),
            Command.create({"name": "at", "header": "At", "value_type": "datetime"}),
            Command.create({"name": "price", "header": "Price", "value_type": "float"}),
        ]
        columns = {column.name: column for column in self.exc_type.tabular_column_ids}
        self.assertEqual(columns["day"]._convert("2026/1/5"), datetime.date(2026, 1, 5))
        self.assertEqual(
            columns["at"]._convert("2026-01-05T09:30:15.5"),
            datetime.datetime(2026, 1, 5, 9, 30, 15),
        )
        self.assertEqual(columns["price"]._convert("1.5"), 1.5)
        record = self._file(
            "Document,Name,Day,At,Price\n"
            "A,a1,2026/1/5,2026-01-05 9:30,1.5\n"
            ",n2,2026-01-06,,2\n"
            "C,c1,20260107,,x\n"
        )
        self._process(record)
        documents = record._split_documents()
        self._process(documents)
        self.assertEqual(self._partners("A").name, "a1")
        self.assertIn(
            "Row 3, doc: no value is not accepted", documents[1].exchange_error
        )
        self.assertIn(
            "Row 4, day: 20260107 is not accepted", documents[2].exchange_error
        )
        self.assertIn("Row 4, price: x is not accepted", documents[2].exchange_error)
        # A file without one of the columns is not read at all.
        record = self._file("Document,Name\nA,a1\n")
        self._process(record)
        self.assertEqual(record.edi_exchange_state, "input_processed_error")
        self.assertIn("Day", record.exchange_error)

    def test_uploaded_file_is_processed(self):
        # In an encoding the rows kept on a document must not be read back in.
        self.exc_type.encoding = "utf-16"
        content = "doc,name\nU,u1\n".encode("utf-16")
        record = self._file(content, edi_exchange_state="new")
        record.action_exchange_process_uploaded()
        self._process(record._split_documents())
        self.assertEqual(self._partners("U").name, "u1")
