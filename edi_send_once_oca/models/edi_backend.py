# Copyright 2026 Camptocamp SA
# @author Simone Orsi <simahawk@gmail.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models
from odoo.exceptions import UserError


class EdiBackend(models.Model):
    _inherit = "edi.backend"

    def _exchange_send(self, exchange_record):
        # OVERRIDE: refuse to send again a record already exported. Raised
        # here, inside the send, the refusal is handled as any other send error
        # (error state, notification, retry).
        self._edi_send_once_check(exchange_record)
        return super()._exchange_send(exchange_record)

    def _edi_send_once_check(self, exchange_record):
        """Raise if the record of the exchange was already exported.

        Only for the exchange types sent only once, and for the records using
        `edi.send.once.consumer.mixin`: the decision is theirs.
        """
        if not exchange_record.type_id.send_once:
            return
        record = exchange_record.record.exists()
        consumer_model = self.pool["edi.send.once.consumer.mixin"]
        if (
            record
            and isinstance(record, consumer_model)
            and record._edi_send_once_already_sent(exchange_record)
        ):
            raise UserError(self.env._("This record was already exported"))
