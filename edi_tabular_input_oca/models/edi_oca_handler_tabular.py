# Copyright 2026 Quartile (https://www.quartile.co)
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

import base64
import csv
import datetime
import io
import json

import openpyxl
from psycopg2 import OperationalError

from odoo import models
from odoo.exceptions import UserError

# The row of the file a row was read from, kept on it for the error messages.
ROW_NO = "_row_no"


class EdiOcaHandlerTabular(models.AbstractModel):
    """Process a CSV or Excel file one document at a time.

    The file is split into one child exchange per document, holding its rows.
    Inherit and implement ``_process_document``.
    """

    _name = "edi.oca.handler.tabular"
    _inherit = "edi.oca.handler.process"
    _description = "EDI OCA Handler Tabular Input"

    # What processing a document lets through. Anything else puts the document
    # in error: left to the caller, it would stop the documents after it.
    _tabular_reraise = (UserError, OperationalError)

    def process(self, exchange_record):
        if not exchange_record.split_key:
            return self._split(exchange_record)
        rows, errors = self._typed_rows(exchange_record, exchange_record._split_rows())
        try:
            errors = errors or self._process_document(exchange_record, rows)
            # What the database refuses is an error of this document too.
            self.env.flush_all()
        except self._tabular_reraise:
            raise
        except Exception as err:
            raise UserError(
                self.env._("%(kind)s: %(error)s", kind=type(err).__name__, error=err)
            ) from err
        if errors:
            # Undoes what the document applied, and puts it in error.
            raise UserError("\n".join(errors))
        return None

    def _process_document(self, exchange_record, rows):
        """Apply the rows of one document, and return its errors as strings."""
        raise NotImplementedError()

    def _is_excel(self, exchange_record):
        return (exchange_record.exchange_filename or "").lower().endswith(".xlsx")

    def _headers(self, columns):
        """Return the header of each column that has one, as ``{name: header}``.

        Columns without any are read by position.
        """
        return {column.name: column.header for column in columns if column.header}

    def _normalize_cell(self, value):
        """Return a spreadsheet cell as the string a CSV would have held."""
        if value is None:
            return ""
        if isinstance(value, bool):
            return str(value)
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        if isinstance(value, datetime.datetime | datetime.date):
            return value.isoformat()
        return str(value).strip()

    def _raw_rows(self, exchange_record):
        """Return the rows of the file that hold a value, as ``(number, row)``."""
        if self._is_excel(exchange_record):
            workbook = openpyxl.load_workbook(
                io.BytesIO(exchange_record._get_file_content(as_bytes=True)),
                read_only=True,
                data_only=True,
            )
            rows = list(workbook[workbook.sheetnames[0]].iter_rows(values_only=True))
            workbook.close()
        else:
            # The mark some programs open a UTF-8 file with is not content.
            text = exchange_record._get_file_content().lstrip("\ufeff")
            rows = csv.reader(io.StringIO(text))
        rows = [[self._normalize_cell(value) for value in row] for row in rows]
        return [(number, row) for number, row in enumerate(rows, 1) if any(row)]

    def _read_rows(self, exchange_record):
        """Return the file content as ``(fieldnames, rows)``.

        Rows are dicts of strings. They are keyed by the columns of the
        exchange type: in their order when none has a header, by the header
        each gives otherwise. Without columns, they are keyed by the header row.
        Each also holds, under ``ROW_NO``, its row in the file.
        """
        exc_type = exchange_record.type_id
        numbered_rows = self._raw_rows(exchange_record)
        columns = exc_type.tabular_column_ids
        headers = self._headers(columns)
        if columns and not headers:
            fieldnames = columns.mapped("name")
            if exc_type.tabular_has_header:
                numbered_rows = numbered_rows[1:]
        elif numbered_rows:
            file_headers = numbered_rows[0][1]
            missing = set(headers.values()) - set(file_headers)
            if missing:
                raise UserError(
                    self.env._(
                        "The file has no column %(column)s.",
                        column=", ".join(sorted(missing)),
                    )
                )
            by_header = {header: name for name, header in headers.items()}
            fieldnames = [by_header.get(header, header) for header in file_headers]
            numbered_rows = numbered_rows[1:]
        else:
            return [], []
        if any(any(values[len(fieldnames) :]) for _number, values in numbered_rows):
            # Not dropped in silence: the layout is not the one agreed.
            raise UserError(
                self.env._(
                    "The file has rows of more than its %(count)s columns.",
                    count=len(fieldnames),
                )
            )
        return fieldnames, [
            dict(zip(fieldnames, values, strict=False), **{ROW_NO: number})
            for number, values in numbered_rows
        ]

    def _group_rows(self, exchange_record, fieldnames, rows):
        """Return the documents of the file as ``{key: rows}``.

        Override to group rows another way.
        """
        column = exchange_record.type_id.tabular_split_column
        if not column:
            # Each row is a document, named by its row in the file.
            return {str(row[ROW_NO]): [row] for row in rows}
        if rows and column not in fieldnames:
            # Each row would pass for a document of its own, and a document be
            # processed in part.
            raise UserError(
                self.env._("The file has no column %(column)s.", column=column)
            )
        documents = {}
        for row in rows:
            # A row without the value cannot be attached to a document, so it
            # is one of its own, named by its row in the file.
            key = row.get(column) or f"?{row[ROW_NO]}"
            documents.setdefault(key, []).append(row)
        return documents

    def _split(self, exchange_record):
        """Create one child exchange per document of the file."""
        fieldnames, rows = self._read_rows(exchange_record)
        documents = self._group_rows(exchange_record, fieldnames, rows)
        # With edi_queue_oca, a file split inside a job would process its
        # documents inside that job too. Each is to have its own.
        exchange_record = exchange_record.with_context(job_uuid=False)
        for key, document_rows in documents.items():
            exchange_record.exchange_create_child_record(
                split_key=key,
                exchange_filename=f"{exchange_record.exchange_filename}-{key}.json",
                exchange_file=base64.b64encode(json.dumps(document_rows).encode()),
                edi_exchange_state="input_received",
            )
        return self.env._("Split into %(count)s documents.", count=len(documents))

    def _typed_rows(self, exchange_record, rows):
        """Return ``(rows, errors)``: the values as the types of their columns."""
        columns = exchange_record.type_id.tabular_column_ids
        kinds = dict(columns._fields["value_type"]._description_selection(self.env))
        typed_rows, errors = [], []
        # The rows of a document corrected by hand may not have their row in
        # the file: they are then counted within the document.
        for index, row in enumerate(rows, start=1):
            typed = dict(row)
            for column in columns:
                value = row.get(column.name) or ""
                try:
                    if not value and column.required:
                        raise ValueError(value)
                    if value or column.value_type == "char":
                        typed[column.name] = column._convert(value)
                    else:
                        typed[column.name] = None
                except ValueError:
                    errors.append(
                        self.env._(
                            "Row %(row)s, %(column)s: %(value)s is not "
                            "accepted (%(kind)s).",
                            row=row.get(ROW_NO) or index,
                            column=column.name,
                            value=value or self.env._("no value"),
                            kind=kinds[column.value_type],
                        )
                    )
            typed_rows.append(typed)
        return typed_rows, errors

    def _write_rows(self, exchange_record, rows):
        """Return rows as a file of the shape ``exchange_record`` came in."""
        exc_type = exchange_record.type_id
        columns = exc_type.tabular_column_ids
        headers = self._headers(columns)
        # Read by position, the file has every column, whatever the rows hold.
        fieldnames = (
            columns.mapped("name")
            if columns and not headers
            else list(
                dict.fromkeys(name for row in rows for name in row if name != ROW_NO)
            )
        )
        lines = [[row.get(name, "") for name in fieldnames] for row in rows]
        if exc_type.tabular_has_header:
            lines.insert(0, [headers.get(name, name) for name in fieldnames])
        if self._is_excel(exchange_record):
            stream = io.BytesIO()
            workbook = openpyxl.Workbook()
            for line in lines:
                workbook.active.append(line)
            workbook.save(stream)
            workbook.close()
            return stream.getvalue()
        text = io.StringIO(newline="")
        csv.writer(text, lineterminator="\r\n").writerows(lines)
        return text.getvalue().encode(exc_type.encoding or "utf-8")
