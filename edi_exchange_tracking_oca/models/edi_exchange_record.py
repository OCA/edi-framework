# Copyright 2026 Camptocamp SA
# @author Simone Orsi <simahawk@gmail.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

from odoo import models


class EdiExchangeRecord(models.Model):
    _inherit = "edi.exchange.record"

    # States meaning that the exchange happened, by direction.
    # Override to add or remove states.
    _edi_tracking_states = {
        "output": ("output_sent", "output_sent_and_processed", "output_sent_and_error"),
        "input": ("input_received",),
    }

    def write(self, vals):
        # OVERRIDE: track the exchange in the same transaction as the state
        res = super().write(vals)
        if "edi_exchange_state" in vals:
            self._edi_tracking_track()
        return res

    def _edi_tracking_track(self):
        """Track the exchanges that happened, for the types tracking them."""
        tracking_model = self.env["edi.exchange.tracking"].sudo()
        for exchange_record in self.sudo():
            states = self._edi_tracking_states.get(exchange_record.direction, ())
            if (
                exchange_record.edi_exchange_state not in states
                or not exchange_record.type_id.track_exchange
            ):
                continue
            record = exchange_record.record
            if not record:
                continue
            tracking_model._edi_tracking_upsert(
                record,
                exchange_record.type_id,
                last_exchange_record_id=exchange_record.id,
            )
            if hasattr(record, "_edi_tracking_invalidate"):
                record._edi_tracking_invalidate()
