# Copyright 2026 Camptocamp SA
# @author Simone Orsi <simahawk@gmail.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models
from odoo.exceptions import AccessError
from odoo.fields import Domain


class EdiSendOnceConsumerMixin(models.AbstractModel):
    """Know whether a record was already exported."""

    _name = "edi.send.once.consumer.mixin"
    _inherit = [
        "edi.exchange.consumer.mixin",
        "edi.exchange.tracking.consumer.mixin",
    ]
    _description = "Common features for the records sent only once"

    edi_exported = fields.Boolean(
        string="Exported",
        compute="_compute_edi_exported",
        search="_search_edi_exported",
        compute_sudo=True,
        help="The record was exported at least once: an exchange of a tracked "
        "exchange type was sent for it.",
    )
    edi_exported_on = fields.Datetime(
        string="Exported on",
        compute="_compute_edi_exported",
        compute_sudo=True,
        help="When the record was last exported. When it is exported only "
        "once, it is also the first export. It stays when the exchange "
        "records are deleted.",
    )

    @api.depends("edi_tracking_ids.write_date")
    def _compute_edi_exported(self):
        for record in self:
            trackings = record.edi_tracking_ids
            record.edi_exported = bool(trackings)
            record.edi_exported_on = max(trackings.mapped("write_date"), default=False)

    def _search_edi_exported(self, operator, value):
        """Search on the trackings of the records."""
        if operator not in ("=", "!="):
            raise NotImplementedError(self.env._("Unsupported operator %s", operator))
        exported = (operator == "=") == bool(value)
        return Domain("edi_tracking_ids", "!=" if exported else "=", False)

    def _edi_tracking_invalidate_fields(self):
        # OVERRIDE: the fields computed from the tracking
        return super()._edi_tracking_invalidate_fields() + [
            "edi_exported",
            "edi_exported_on",
        ]

    def _edi_send_once_already_sent(self, exchange_record):
        """Tell if the record was already exported, before this exchange.

        This is the hook to override to change what "already exported" means.

        By default the record is exported if it is tracked, whatever the
        exchange type that exported it.

        If the exchange type checks its own exchanges only
        (`send_once_same_type`), the record is exported if an exchange of the
        same type was sent for it.
        """
        self.ensure_one()
        if exchange_record.type_id.send_once_same_type:
            return bool(self.edi_tracking_get(exchange_record.type_id))
        return self.edi_exported

    def action_edi_send_once_reset(self):
        """Forget that the records were exported, to export them again.

        It deletes the trackings of the records, with the payloads they hold.
        Reserved to the users of the group *EDI Force send once*. The reset is
        logged in the chatter of the records that have one. Nothing is sent: the
        records can be changed first, then exported as usual.

        :raise AccessError: when the user is not allowed to force it
        """
        if not self.env.user.has_group("edi_send_once_oca.group_edi_force_send_once"):
            raise AccessError(
                self.env._("Only the users allowed to force it can reset the export.")
            )
        records = self.sudo().filtered("edi_exported")
        for record in records:
            if hasattr(record, "message_post"):
                record.message_post(
                    body=self.env._(
                        "EDI export reset by %(user)s, previously exported on "
                        "%(date)s.",
                        user=self.env.user.display_name,
                        date=fields.Datetime.to_string(record.edi_exported_on),
                    )
                )
        records.edi_tracking_ids.unlink()
        records._edi_tracking_invalidate()
        return True
