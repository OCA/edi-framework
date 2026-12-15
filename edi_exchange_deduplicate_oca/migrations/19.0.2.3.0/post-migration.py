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
    Databases coming from before 19.0.2.2.0 are already handled by the
    pre-migration of 19.0.2.2.0, which flags the former `obsolete` records:
    nothing to guess for them.
    Limitation: for databases already on 19.0.2.2.0 the origin of the
    cancellation is unknown for the records cancelled since, so manually
    cancelled records of types having `deduplicate_on_exchange` (or
    `deduplicate_unchanged_payload`, if installed) enabled are flagged as well.
    """
    if parse_version(version) < parse_version("19.0.2.2.0"):
        return
    cr.execute(
        """
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'edi_exchange_type'
        AND column_name = 'deduplicate_unchanged_payload'
        """
    )
    # The column exists only if edi_exchange_deduplicate_payload_oca is installed
    payload_dedup = bool(cr.fetchone())
    query = """
        UPDATE edi_exchange_record rec
        SET deduplicated = TRUE
        FROM edi_exchange_type typ
        WHERE rec.type_id = typ.id
        AND typ.deduplicate_on_exchange
        AND rec.edi_exchange_state = 'cancelled'
        AND rec.deduplicated IS NOT TRUE
    """
    if payload_dedup:
        query = """
            UPDATE edi_exchange_record rec
            SET deduplicated = TRUE
            FROM edi_exchange_type typ
            WHERE rec.type_id = typ.id
            AND (typ.deduplicate_on_exchange OR typ.deduplicate_unchanged_payload)
            AND rec.edi_exchange_state = 'cancelled'
            AND rec.deduplicated IS NOT TRUE
        """
    cr.execute(query)
    _logger.info("Flagged %d cancelled records as deduplicated.", cr.rowcount)
