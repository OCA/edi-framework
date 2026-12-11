# Copyright 2024 Camptocamp SA
# @author Silvio Gregorini <silvio.gregorini@camptocamp.com>
# @author Ricardo Almeida Soares <ricardo.almeidasoares@camptocamp.com>
# @author Simone Orsi <simahawk@gmail.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

import logging

from odoo import models

_logger = logging.getLogger(__name__)


class EDIBackend(models.Model):
    _inherit = "edi.backend"

    def _failed_output_check_send_msg(self):
        return "Nothing to do. Likely already sent or obsolete."

    def _cron_delete_obsolete_records(self, **kw):
        for backend in self:
            backend._delete_obsolete_records(**kw)

    def _delete_obsolete_records(self, record_ids=None, **kw):
        """Cleanup obsolete records.

        Delete records cancelled by the deduplication mechanism, belonging
        to types with `delete_obsolete_records` flag on.
        """
        obsolete_records = self.exchange_record_model.search(
            self._obsolete_records_domain(record_ids=record_ids)
        )
        _logger.info(
            "EDI Exchange delete records: found %d obsolete records to delete.",
            len(obsolete_records),
        )
        if obsolete_records:
            obsolete_records.unlink()

    def _obsolete_records_domain(self, record_ids=None):
        """Domain for the obsolete records to delete.

        Only records cancelled by deduplication are considered, for types
        having the delete flag on.
        Manually cancelled records (or cancelled by other modules) are kept.
        """
        domain = [
            ("backend_id", "=", self.id),
            ("edi_exchange_state", "=", "cancelled"),
            ("deduplicated", "=", True),
            ("type_id.delete_obsolete_records", "=", True),
        ]
        if record_ids:
            domain.append(("id", "in", record_ids))
        return domain
