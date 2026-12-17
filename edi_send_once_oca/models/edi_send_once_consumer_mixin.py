# Copyright 2026 Camptocamp SA
# @author Simone Orsi <simahawk@gmail.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, models
from odoo.exceptions import AccessError


class EdiSendOnceConsumerMixin(models.AbstractModel):
    """Keep track of the export of a record."""

    _name = "edi.send.once.consumer.mixin"
    _inherit = "edi.exchange.consumer.mixin"
    _description = "Common features for the records sent only once"

    edi_exported_on = fields.Datetime(
        string="Exported on",
        readonly=True,
        copy=False,
        help="When the record was exported by an outgoing exchange, of any "
        "exchange type sent only once. It means that the record has been "
        "exported at least once. It holds the date of the last export: when "
        "the record is exported only once, it is also the first one.",
    )

    def _edi_send_once_exchange_sent(self, exchange_record):
        """Store the date of the export when the exchange is sent.

        Only for the exchange types sent only once.
        """
        self.ensure_one()
        if exchange_record.type_id.send_once:
            self.edi_exported_on = fields.Datetime.now()

    def _edi_send_once_already_sent(self, exchange_record):
        """Tell if the record was already exported, before this exchange.

        This is the hook to override to change what "already exported" means.

        By default the record is exported if it has an *Exported on* date,
        whatever the exchange type that exported it.

        If the exchange type checks its own exchanges only
        (`send_once_same_type`), the record is exported if another exchange of
        the same type was sent for it. The exchange records are the only
        source, so it does not work if they were deleted (vacuum).
        """
        self.ensure_one()
        if exchange_record.type_id.send_once_same_type:
            return self._has_exchange_record(
                exchange_record.type_id,
                extra_domain=[
                    ("id", "!=", exchange_record.id),
                    (
                        "edi_exchange_state",
                        "in",
                        exchange_record._edi_send_once_sent_states,
                    ),
                ],
            )
        return bool(self.edi_exported_on)

    def action_edi_send_once_reset(self):
        """Forget that the records were exported, to export them again.

        Reserved to the users of the group *EDI Force send once*. The reset is
        logged in the chatter of the records that have one. Nothing is sent: the
        records can be changed first, then exported as usual.

        :raise AccessError: when the user is not allowed to force it
        """
        if not self.env.user.has_group("edi_send_once_oca.group_edi_force_send_once"):
            raise AccessError(
                self.env._("Only the users allowed to force it can reset the export.")
            )
        records = self.sudo().filtered("edi_exported_on")
        for record in records:
            if hasattr(record, "message_post"):
                record.message_post(
                    body=self.env._(
                        "EDI export date reset by %(user)s, previously exported "
                        "on %(date)s.",
                        user=self.env.user.display_name,
                        date=fields.Datetime.to_string(record.edi_exported_on),
                    )
                )
        records.edi_exported_on = False
        return True
