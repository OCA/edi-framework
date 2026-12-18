# Copyright 2026 Camptocamp SA
# @author Simone Orsi <simahawk@gmail.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class EdiExchangeType(models.Model):
    _inherit = "edi.exchange.type"

    send_once = fields.Boolean(
        string="Send only once",
        help="Once an exchange of this type is sent, the record is marked as "
        "exported and the sending of another exchange for it is refused. The "
        "exchanges of this type are tracked.",
    )
    send_once_same_type = fields.Boolean(
        string="Check this exchange type only",
        help="Refuse the record only if an exchange of this exchange type was "
        "already sent for it, instead of any exchange tracked.",
    )

    @api.depends("send_once")
    def _compute_track_exchange(self):
        # OVERRIDE: the exchanges sent only once are tracked, it is how the
        # record is known as exported.
        res = super()._compute_track_exchange()
        for exchange_type in self:
            if exchange_type.send_once:
                exchange_type.track_exchange = True
        return res
