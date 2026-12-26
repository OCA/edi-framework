# Copyright 2026 Quartile (https://www.quartile.co)
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
{
    "name": "EDI Tabular Input",
    "summary": "Receive a CSV or Excel file and process each of its documents "
    "as an exchange of its own",
    "version": "19.0.1.0.0",
    "category": "EDI",
    "author": "Quartile, Odoo Community Association (OCA)",
    "maintainers": ["yostashiro", "AungKoKoLin1997"],
    "website": "https://github.com/OCA/edi-framework",
    "license": "LGPL-3",
    "depends": ["edi_core_oca"],
    "external_dependencies": {"python": ["openpyxl"]},
    "data": [
        "security/ir.model.access.csv",
        "data/ir_cron.xml",
        "views/edi_exchange_type_views.xml",
        "views/edi_exchange_record_views.xml",
    ],
    "installable": True,
}
