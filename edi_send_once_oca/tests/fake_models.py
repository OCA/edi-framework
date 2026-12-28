# Copyright 2026 Camptocamp SA
# @author Simone Orsi <simahawk@gmail.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, models


class EdiSendOnceConsumerTest(models.Model):
    _name = "edi.send.once.consumer.test"
    _inherit = ["edi.send.once.consumer.mixin"]
    _description = "Model used only for test"

    name = fields.Char()
