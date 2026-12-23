# Copyright 2026 Quartile (https://www.quartile.co)
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

import datetime
import re

from odoo import fields, models

# 2026-01-05, 2026/1/5, and with a time 2026-01-05 9:30 or 2026-01-05T09:30:15.
DATE_TIME_PATTERN = re.compile(
    r"""
    (\d{4}) [-/] (\d{1,2}) [-/] (\d{1,2})  # year, month, day
    (?:                                    # then, if any, a time
        [T\ ] (\d{1,2}) : (\d{2})          # hour and minute
        (?: : (\d{2}) )?                   # seconds
        (?: \.\d+ )?                       # their fraction, left out
    )?
    $""",
    re.VERBOSE,
)


class EDIExchangeTypeColumn(models.Model):
    _name = "edi.exchange.type.column"
    _description = "EDI Exchange Type Column"
    _order = "sequence, id"

    type_id = fields.Many2one(
        "edi.exchange.type",
        string="Exchange Type",
        required=True,
        index=True,
        ondelete="cascade",
    )
    sequence = fields.Integer(default=10)
    name = fields.Char(
        required=True, help="Name the handler reads the value of the column by."
    )
    header = fields.Char(
        help="Text of the header row that marks the column, for a file read by "
        "its header. Leave empty on every column to read the file by position.",
    )
    value_type = fields.Selection(
        [
            ("char", "Text"),
            ("integer", "Integer"),
            ("float", "Decimal"),
            ("date", "Date"),
            ("datetime", "Date and Time"),
        ],
        string="Type",
        required=True,
        default="char",
        help="A value that is not of this type rejects its document. A date is "
        "written year first, as 2026-01-05 or 2026/1/5, and a time follows it "
        "as 9:30 or 09:30:15. A date and time is handed over as the file gives "
        "it, with no time zone applied.",
    )
    required = fields.Boolean(help="A row without a value here rejects its document.")

    def _moment(self, value):
        match = DATE_TIME_PATTERN.match(value)
        if not match:
            raise ValueError(value)
        return datetime.datetime(*(int(part or 0) for part in match.groups()))

    def _convert(self, value):
        """Return the value of a cell as its type; raise ``ValueError`` if not one."""
        self.ensure_one()
        if self.value_type == "char":
            return value
        if self.value_type == "integer":
            return int(value)
        if self.value_type == "float":
            return float(value)
        moment = self._moment(value)
        return moment if self.value_type == "datetime" else moment.date()
