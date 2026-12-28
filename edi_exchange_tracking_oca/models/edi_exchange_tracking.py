# Copyright 2026 Camptocamp SA
# @author Simone Orsi <simahawk@gmail.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

from psycopg2.errors import UniqueViolation

from odoo import api, fields, models
from odoo.tools import mute_logger


class EdiExchangeTracking(models.Model):
    """Light trace of the exchanges of a record, one per record and exchange type.

    The row is created by the first exchange of the type and written by the
    next ones: its creation date is the date of the first exchange, its
    write date the date of the last one. It does not depend on the exchange
    records, that can be deleted.
    """

    _name = "edi.exchange.tracking"
    _description = "EDI exchange tracking"
    _order = "write_date desc, id desc"

    model = fields.Char(required=True, index=True)
    res_id = fields.Many2oneReference(
        string="Record", model_field="model", required=True, index=True
    )
    type_id = fields.Many2one(
        comodel_name="edi.exchange.type",
        string="Exchange type",
        required=True,
        index=True,
        ondelete="cascade",
    )
    last_exchange_record_id = fields.Many2one(
        comodel_name="edi.exchange.record",
        string="Last exchange",
        ondelete="set null",
        help="The last exchange tracked. Empty if it was deleted.",
    )
    payload = fields.Json(
        help="The payload last exported, for the exchange types tracking it.",
    )

    _record_type_uniq = models.Constraint(
        "unique(model, res_id, type_id)",
        "Only one tracking is allowed per record and exchange type.",
    )

    @api.model
    def _edi_tracking_find(self, record, exchange_type):
        """Return the tracking of `record` for `exchange_type`, if any."""
        record.ensure_one()
        return self.search(
            [
                ("model", "=", record._name),
                ("res_id", "=", record.id),
                ("type_id", "=", exchange_type.id),
            ],
            limit=1,
        )

    @api.model
    def _edi_tracking_upsert(self, record, exchange_type, **vals):
        """Write `vals` on the tracking of the record, create it if needed.

        Any write moves the write date, that is the date of the last exchange.
        When a concurrent transaction created the tracking of the same record
        and type in the meantime, raise the error
        `_edi_tracking_concurrent_create_error()` returns. This transaction
        stays usable.
        """
        record.ensure_one()
        tracking = self._edi_tracking_find(record, exchange_type)
        if tracking:
            tracking.write(vals)
            return tracking
        # Another transaction may have created the tracking after this one
        # started, unseen by the lookup above.
        try:
            with self.env.cr.savepoint(), mute_logger("odoo.sql_db"):
                return self.create(
                    {
                        "model": record._name,
                        "res_id": record.id,
                        "type_id": exchange_type.id,
                        **vals,
                    }
                )
        except UniqueViolation as err:
            error = self._edi_tracking_concurrent_create_error(
                record, exchange_type, err
            )
            if error is err:
                raise
            raise error from err

    @api.model
    def _edi_tracking_concurrent_create_error(self, record, exchange_type, error):
        """Return the error to raise when the tracking exists already.

        `error` is the `UniqueViolation` of the insert, returned by default.
        Override to raise another error, e.g. to retry the exporting job.
        """
        return error

    @api.autovacuum
    def _gc_edi_exchange_tracking(self):
        """Delete the trackings of the records that do not exist any more."""
        models_ = [
            group[0] for group in self._read_group([], groupby=["model"]) if group[0]
        ]
        for model in models_:
            if model not in self.env:
                continue
            trackings = self.search([("model", "=", model)])
            existing = self.env[model].browse(trackings.mapped("res_id")).exists()
            trackings.filtered(lambda t, ids=existing.ids: t.res_id not in ids).unlink()
