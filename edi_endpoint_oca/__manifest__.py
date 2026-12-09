# Copyright 2021 Camptocamp SA
# @author: Simone Orsi <simone.orsi@camptocamp.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

{
    "name": "EDI endpoint",
    "summary": "Configure custom endpoints for the EDI framework",
    "version": "20.0.1.0.0",
    "development_status": "Beta",
    "license": "LGPL-3",
    "website": "https://github.com/OCA/edi-framework",
    "author": "Camptocamp,Odoo Community Association (OCA)",
    "depends": ["base_edi", "edi_core_oca", "endpoint"],
    "data": [
        "security/ir.access.csv",
        "data/server_action.xml",
        "views/edi_backend_views.xml",
        "views/edi_endpoint_views.xml",
        "views/edi_exchange_record_views.xml",
    ],
    "demo": ["demo/edi_backend_demo.xml"],
}
