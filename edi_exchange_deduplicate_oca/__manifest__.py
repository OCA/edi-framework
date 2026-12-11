# Copyright 2024 Camptocamp SA
# @author Silvio Gregorini <silvio.gregorini@camptocamp.com>
# @author Ricardo Almeida Soares <ricardo.almeidasoares@camptocamp.com>
# @author Simone Orsi <simahawk@gmail.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

{
    "name": "Edi Exchange Deduplicate OCA",
    "summary": """
        Introduce a deduplication mechanism at the sending step""",
    "version": "18.0.1.2.0",
    "license": "LGPL-3",
    "author": "Camptocamp,Odoo Community Association (OCA)",
    "maintainers": ["simahawk", "etobella"],
    "website": "https://github.com/OCA/edi-framework",
    "depends": ["edi_core_oca"],
    "data": [
        "data/cron.xml",
        "views/edi_exchange_type_views.xml",
        "views/edi_exchange_record_views.xml",
    ],
    "demo": [],
}
