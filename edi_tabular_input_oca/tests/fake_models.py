# Copyright 2026 Quartile (https://www.quartile.co)
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import models


class EdiTabularTestHandler(models.AbstractModel):
    _name = "edi.tabular.test.handler"
    _inherit = "edi.oca.handler.tabular"
    _description = "Model used only for test"

    def _process_document(self, exchange_record, rows):
        errors = []
        for row in rows:
            self.env["res.partner"].create({"name": row["name"], "ref": row["doc"]})
            if row["name"] == "crash":
                raise ZeroDivisionError()
            if row["name"] == "twice":
                # Refused by the database only once written to it.
                params = self.env["ir.config_parameter"].create(
                    [{"key": f"tabular.test.{n}", "value": "1"} for n in range(2)]
                )
                params[1].key = params[0].key
            if row["name"] == "bad":
                errors.append(f"{row['doc']}: bad name")
        return errors
