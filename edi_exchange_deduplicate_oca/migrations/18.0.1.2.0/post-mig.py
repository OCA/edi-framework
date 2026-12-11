# Copyright 2026 Camptocamp SA
# @author Simone Orsi <simahawk@gmail.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

import logging

from odoo.tools import parse_version

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    """Flag as `deduplicated` the cancelled records of deduplicating types.

    Before this version, every cancelled record of a type with the delete flag
    on was cleaned up. Records converted from the former `obsolete` state to
    `cancelled` must keep being cleaned up, hence they are flagged.
    Databases coming from before 18.0.1.1.0 are already handled by the
    pre-migration of 18.0.1.1.0, which flags the former `obsolete` records:
    nothing to guess for them.
    Limitation: for databases already on 18.0.1.1.0 the origin of the
    cancellation is unknown for the records cancelled since, so manually
    cancelled records of types having `deduplicate_on_send` enabled are
    flagged as well. As 18.0.1.1.0 deleted every cancelled record daily, these
    are only the ones created since the last cleanup.
    """
    if parse_version(version) < parse_version("18.0.1.1.0"):
        return
    cr.execute(
        """
        UPDATE edi_exchange_record rec
        SET deduplicated = TRUE
        FROM edi_exchange_type typ
        WHERE rec.type_id = typ.id
        AND typ.deduplicate_on_send
        AND rec.edi_exchange_state = 'cancelled'
        AND rec.deduplicated IS NOT TRUE
        """
    )
    _logger.info("Flagged %d cancelled records as deduplicated.", cr.rowcount)
