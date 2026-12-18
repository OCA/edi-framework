# Copyright 2026 Camptocamp SA
# @author Simone Orsi <simahawk@gmail.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

from odoo import fields, models
from odoo.exceptions import UserError


class EdiExchangeTrackingConsumerMixin(models.AbstractModel):
    """Give a record access to the tracking of its exchanges and of its payload."""

    _name = "edi.exchange.tracking.consumer.mixin"
    _description = "EDI exchange tracking consumer mixin"

    edi_tracking_ids = fields.One2many(
        comodel_name="edi.exchange.tracking",
        inverse_name="res_id",
        string="EDI tracking",
        bypass_search_access=True,
        copy=False,
        readonly=True,
    )

    def unlink(self):
        # OVERRIDE: the tracking has no foreign key to the record
        trackings = (
            self.env["edi.exchange.tracking"]
            .sudo()
            .search([("model", "=", self._name), ("res_id", "in", self.ids)])
        )
        res = super().unlink()
        trackings.unlink()
        return res

    def _edi_tracking_invalidate_fields(self):
        """Return the fields to invalidate when the tracking of a record changes.

        Extend it for the fields computed from the tracking.
        """
        return ["edi_tracking_ids"]

    def _edi_tracking_invalidate(self):
        """Forget the cached tracking of the records."""
        self.invalidate_recordset(self._edi_tracking_invalidate_fields())

    def edi_tracking_get(self, exchange_type):
        """Return the tracking of this record for `exchange_type`, if any."""
        self.ensure_one()
        return self.env["edi.exchange.tracking"]._edi_tracking_find(
            self.sudo(), exchange_type
        )

    def edi_payload_get_output(self, exchange_type):
        """Return the payload stored for this record, or an empty dict.

        It is the payload exported by `exchange_type`.
        """
        return self.edi_tracking_get(exchange_type).sudo().payload or {}

    def edi_payload_set_output(self, payload, exchange_type):
        """Store `payload` for this record, replacing the previous one.

        :raise UserError: when `exchange_type` does not track the payload
        """
        self.ensure_one()
        if not exchange_type.track_payload:
            raise UserError(
                self.env._(
                    "The exchange type %(type)s does not track the exported payload.",
                    type=exchange_type.display_name,
                )
            )
        tracking = (
            self.env["edi.exchange.tracking"]
            .sudo()
            ._edi_tracking_upsert(self.sudo(), exchange_type, payload=payload or {})
        )
        self._edi_tracking_invalidate()
        return tracking

    def _edi_payload_has_changes(self, payload, exchange_type):
        """Tell whether `payload` holds anything not exported yet.

        True when nothing was exported for this record, or when a key of
        `payload` holds a value different from the stored one.
        """
        self.ensure_one()
        exported = self.edi_payload_get_output(exchange_type)
        return not exported or not all(
            exported.get(key) == value for key, value in payload.items()
        )
