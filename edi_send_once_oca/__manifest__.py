# Copyright 2026 Camptocamp SA
# @author Simone Orsi <simahawk@gmail.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
{
    "name": "EDI Send Once",
    "summary": "Send the records of an exchange type only once",
    "version": "19.0.1.0.0",
    "category": "EDI",
    "author": "Camptocamp, Odoo Community Association (OCA)",
    "website": "https://github.com/OCA/edi-framework",
    "license": "AGPL-3",
    "maintainers": ["simahawk"],
    "depends": ["edi_exchange_tracking_oca"],
    "data": [
        "security/res_groups.xml",
        "views/edi_exchange_type_views.xml",
    ],
}
