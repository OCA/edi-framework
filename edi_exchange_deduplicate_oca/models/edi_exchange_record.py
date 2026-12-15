# Copyright 2024 Camptocamp SA
# @author Silvio Gregorini <silvio.gregorini@camptocamp.com>
# @author Ricardo Almeida Soares <ricardo.almeidasoares@camptocamp.com>
# @author Simone Orsi <simahawk@gmail.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

from odoo import api, fields, models
from odoo.fields import Domain


class EDIExchangeRecord(models.Model):
    _inherit = "edi.exchange.record"

    block_obsolescence = fields.Boolean(
        default=False,
        help="Flag record that can never be marked as obsolete",
    )
    deduplicated = fields.Boolean(
        readonly=True,
        copy=False,
        help="Technical flag: the record has been cancelled by the deduplication "
        "mechanism because a fresher one exists. "
        "Only these records are subject to the automatic cleanup.",
    )

    @api.constrains("edi_exchange_state")
    def _constrain_edi_exchange_state(self):
        # Remove `obsolete` record for this check
        self = self.filtered(lambda r: r.edi_exchange_state != "cancelled")
        return super()._constrain_edi_exchange_state()

    @api.autovacuum
    def _gc_delete_obsolete_records(self):
        """Delete the obsolete records, oldest first, in batches of 1000.

        Called from the base autovacuum cron, which commits after each batch
        and calls it again while it returns remaining records.
        """
        limit = 1000
        records = self.search(
            self._obsolete_records_domain(),
            order="create_date",
            limit=limit + 1,
        )
        records[:limit].sudo().unlink()
        return len(records[:limit]), len(records) > limit

    @api.model
    def _obsolete_records_domain(self):
        """Domain of the obsolete records the autovacuum deletes."""
        return (
            Domain("edi_exchange_state", "=", "cancelled")
            & Domain("deduplicated", "=", True)
            & Domain("type_id.delete_obsolete_records", "=", True)
        )

    def write(self, vals):
        # The flag is meaningful only on cancelled records.
        if (
            vals.get("edi_exchange_state", "cancelled") != "cancelled"
            and "deduplicated" not in vals
        ):
            vals = dict(vals, deduplicated=False)
        return super().write(vals)

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        for rec in records:
            if rec.type_id.deduplicate_on_exchange:
                obsoleted_records = rec._edi_get_duplicates()
                if obsoleted_records:
                    obsoleted_records._mark_as_deduplicated()
        return records

    def _mark_as_deduplicated(self):
        """Cancel the records and flag them as deduplicated.

        Only records flagged this way are deleted by the cleanup.
        """
        self.write({"edi_exchange_state": "cancelled", "deduplicated": True})

    def _edi_get_duplicates(self, count=False):
        self.ensure_one()
        edi_exchange_state_to_check = list(
            self.type_id._deduplicate_get_exchange_record_states()
        )
        return (self.search_count if count else self.search)(
            Domain(
                [
                    ("id", "<", self.id),
                    ("res_id", "=", self.res_id),
                    ("model", "=", self.model),
                    ("type_id", "=", self.type_id.id),
                    ("edi_exchange_state", "in", edi_exchange_state_to_check),
                    ("block_obsolescence", "=", False),
                ],
            )
        )
