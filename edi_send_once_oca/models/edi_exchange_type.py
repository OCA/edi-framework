# Copyright 2026 Camptocamp SA
# @author Simone Orsi <simahawk@gmail.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, models


class EdiExchangeType(models.Model):
    _inherit = "edi.exchange.type"

    send_once = fields.Boolean(
        string="Send only once",
        help="Once an exchange of this type is sent, the record is marked as "
        "exported and the sending of another exchange for it is refused.",
    )
    send_once_same_type = fields.Boolean(
        string="Check this exchange type only",
        help="Refuse the record only if an exchange of this exchange type was "
        "already sent for it, instead of any outgoing exchange. It relies on "
        "the exchange records: it does not work if they are deleted.",
    )
