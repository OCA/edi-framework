# Copyright 2026 Camptocamp SA (https://camptocamp.com/)
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

from openupgradelib import openupgrade


@openupgrade.migrate()
def migrate(env, version):
    """Replace the removed 'obsolete' state by 'cancelled'.

    Migrate ``edi_exchange_state`` values and drop 'obsolete' from the states
    checked by the deduplication of the exchange types.
    The former obsolete records are flagged as deduplicated (the field may not
    exist yet at this point): they are the ones the cleanup must keep deleting.
    """
    openupgrade.logged_query(
        env.cr,
        "ALTER TABLE edi_exchange_record ADD COLUMN IF NOT EXISTS deduplicated boolean",
    )
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE edi_exchange_record
        SET deduplicated = TRUE
        WHERE edi_exchange_state = 'obsolete'
        """,
    )
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE edi_exchange_record
        SET edi_exchange_state = 'cancelled'
        WHERE edi_exchange_state = 'obsolete'
        """,
    )
    # 'obsolete' no longer exists: records of this state are 'cancelled' now,
    # and already cancelled by deduplication, so there is nothing to check.
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE edi_exchange_type
        SET deduplicate_on_exchange_record_status = NULLIF(
            array_to_string(
                array_remove(
                    string_to_array(
                        replace(deduplicate_on_exchange_record_status, ' ', ''), ','
                    ),
                    'obsolete'
                ),
                ','
            ),
            ''
        )
        WHERE position('obsolete' in deduplicate_on_exchange_record_status) > 0
        """,
    )
