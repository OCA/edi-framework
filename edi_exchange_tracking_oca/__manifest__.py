# Copyright 2026 Camptocamp SA
# @author Simone Orsi <simahawk@gmail.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).
{
    "name": "EDI Exchange Tracking",
    "summary": "Keep track of the exchanges of each record, and of the payload "
    "exported, without keeping the exchange records",
    "version": "19.0.1.0.0",
    "category": "EDI",
    "author": "Camptocamp, Odoo Community Association (OCA)",
    "website": "https://github.com/OCA/edi-framework",
    "license": "LGPL-3",
    "maintainers": ["simahawk"],
    "depends": ["edi_core_oca"],
    "data": [
        "security/ir.model.access.csv",
        "views/edi_exchange_type_views.xml",
        "views/edi_exchange_tracking_views.xml",
    ],
}
