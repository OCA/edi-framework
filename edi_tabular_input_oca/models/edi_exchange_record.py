# Copyright 2026 Quartile (https://www.quartile.co)
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

import base64
import json

from odoo import api, fields, models
from odoo.tools import SQL

# A document is settled once processed, in error or cancelled.
SETTLED_STATES = ("input_processed", "input_processed_error", "cancelled")


class EDIExchangeRecord(models.Model):
    _inherit = "edi.exchange.record"

    split_key = fields.Char(
        "Document Key",
        readonly=True,
        index=True,
        help="What names, in the parent file, the document this exchange carries.",
    )
    split_state = fields.Selection(
        [
            ("pending", "In Progress"),
            ("done", "All Processed"),
            ("partial", "Some in Error"),
            ("error", "All in Error"),
        ],
        string="Document Status",
        compute="_compute_split_state",
        help="What became of the documents this file was split into.",
    )
    split_concluded = fields.Boolean(
        readonly=True,
        copy=False,
        help="Set once every document of this file is processed, in error or "
        "cancelled.",
    )

    @api.depends("related_exchange_ids.edi_exchange_state")
    def _compute_split_state(self):
        for rec in self:
            states = set(rec._split_documents().mapped("edi_exchange_state"))
            if not states:
                rec.split_state = False
            elif states - set(SETTLED_STATES):
                rec.split_state = "pending"
            elif "input_processed_error" not in states:
                rec.split_state = "done"
            elif "input_processed" in states:
                rec.split_state = "partial"
            else:
                rec.split_state = "error"

    def write(self, vals):
        documents = self.browse()
        if "edi_exchange_state" in vals:
            documents = self.filtered("split_key")
        files = documents.filtered(
            lambda r: r.edi_exchange_state in SETTLED_STATES
        ).parent_id
        res = super().write(vals)
        if documents:
            if files:
                # A document retried or processed again reopens its file.
                # Written whatever the value is: a conclusion that is running
                # then fails, and is run again, rather than concluding on
                # what it saw before.
                files.flush_recordset(["split_concluded"])
                self.env.cr.execute(
                    SQL(
                        "UPDATE edi_exchange_record SET split_concluded = FALSE"
                        " WHERE id IN %s",
                        tuple(files.ids),
                    )
                )
                files.invalidate_recordset(["split_concluded"])
            # Documents settle in parallel, each blind to the others, so
            # their file is checked once this transaction is committed.
            self.env.ref("edi_tabular_input_oca.cron_split_conclude")._trigger()
        return res

    def _split_documents(self):
        # In the order their documents first appear in the file; the framework's
        # own order lists the latest exchanged first.
        return self.related_exchange_ids.filtered("split_key").sorted("id")

    def _split_rows(self):
        """Return the rows this document was given."""
        # Not through the encoding of the type, which is that of the file.
        return json.loads(base64.b64decode(self.exchange_file))

    def _split_error_rows(self):
        """Return the rows of the documents in error, as the file gave them."""
        return [
            row
            for document in self._split_documents()
            if document.edi_exchange_state == "input_processed_error"
            for row in document._split_rows()
        ]

    def _on_split_concluded(self):
        """Hook: every document of this file is settled."""

    @api.model
    def _cron_split_conclude(self):
        """Conclude the files whose documents are all settled."""
        files = self.search(
            [
                ("split_concluded", "=", False),
                ("related_exchange_ids.split_key", "!=", False),
            ]
        )
        for rec in files.filtered(lambda r: r.split_state != "pending"):
            rec.split_concluded = True
            rec._on_split_concluded()

    def action_exchange_process_uploaded(self):
        """Process a file uploaded by hand on a new input exchange."""
        self.ensure_one()
        self.edi_exchange_state = "input_received"
        return self.action_exchange_process()
