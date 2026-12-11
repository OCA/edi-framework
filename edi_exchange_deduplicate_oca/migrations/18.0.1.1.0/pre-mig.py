# Copyright 2026 Camptocamp SA (https://camptocamp.com/)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


@openupgrade.migrate()
def migrate(env, version):
    """Migrate ``edi_exchange_state`` values from 'obsolete' to 'cancelled'.

    The former obsolete records are flagged as deduplicated (the field does
    not exist yet at this point): they are the ones the cleanup must keep
    deleting.
    """
    openupgrade.logged_query(
        env.cr,
        "ALTER TABLE edi_exchange_record "
        "ADD COLUMN IF NOT EXISTS deduplicated boolean",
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
