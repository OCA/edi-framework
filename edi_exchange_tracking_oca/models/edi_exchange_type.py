# Copyright 2026 Camptocamp SA
# @author Simone Orsi <simahawk@gmail.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

from odoo import api, fields, models


class EdiExchangeType(models.Model):
    _inherit = "edi.exchange.type"

    track_exchange = fields.Boolean(
        string="Track exchanges",
        compute="_compute_track_exchange",
        store=True,
        readonly=False,
        help="Keep a light trace of the exchanges of this type for each "
        "record (date of the first and of the last one), that stays when the "
        "exchange records are deleted.",
    )
    track_payload = fields.Boolean(
        string="Track the exported payload",
        help="Keep, for each record, the payload last exported by this "
        "exchange type, to send only what changed. Needs the exchanges to be "
        "tracked.",
    )

    @api.depends("track_payload")
    def _compute_track_exchange(self):
        for exchange_type in self:
            if exchange_type.track_payload:
                exchange_type.track_exchange = True
