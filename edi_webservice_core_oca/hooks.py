# Copyright 2026 Camptocamp SA
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from openupgradelib import openupgrade

# xids to pass to the new module
MOVED_XMLIDS = [
    "access_webservice_backend_edi_manager",
    "edi_backend_view_form",
]


def pre_init_hook(env):
    """Reuse `edi_webservice_oca`'s pre-split records instead of duplicating them."""
    openupgrade.rename_xmlids(
        env.cr,
        [
            (f"edi_webservice_oca.{xmlid}", f"edi_webservice_core_oca.{xmlid}")
            for xmlid in MOVED_XMLIDS
        ],
    )


def uninstall_hook(env):
    """Remove the Webservice User group implied by the EDI User group.

    The implication is a link added to a group of another module: it would
    stay after uninstalling this module, with the group given to the EDI users.
    """
    env.ref("base_edi.group_edi_user")._remove_group(
        env.ref("webservice_core.group_webservice_user")
    )
