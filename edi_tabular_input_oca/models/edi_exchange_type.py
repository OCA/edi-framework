# Copyright 2026 Quartile (https://www.quartile.co)
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class EDIExchangeType(models.Model):
    _inherit = "edi.exchange.type"

    tabular_has_header = fields.Boolean(
        "Header Row",
        default=True,
        help="Whether the first row of a file that is not empty holds the column "
        "names.",
    )
    tabular_column_ids = fields.One2many(
        "edi.exchange.type.column",
        "type_id",
        string="Columns",
        copy=True,
        help="The columns of a file, in the order they appear in it. Leave "
        "empty to take every column as text under the name its header gives.",
    )
    tabular_split_column = fields.Char(
        "Document Column",
        help="Name of the column, not its header, whose value tells which rows "
        "make one document: rows sharing it are processed all or not at all, "
        "as one exchange. Leave empty to process every row on its own.",
    )

    @api.constrains("tabular_has_header", "tabular_column_ids")
    def _check_tabular_columns(self):
        for exc_type in self:
            columns = exc_type.tabular_column_ids
            with_header = columns.filtered("header")
            if not exc_type.tabular_has_header and (with_header or not columns):
                raise ValidationError(
                    self.env._(
                        "%(type)s has no header row, so its columns are required, "
                        "and are read by position.",
                        type=exc_type.name,
                    )
                )
            if with_header and with_header != columns:
                raise ValidationError(
                    self.env._(
                        "Give a header to every column of %(type)s, or to none.",
                        type=exc_type.name,
                    )
                )
