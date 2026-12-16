# Copyright 2026 Camptocamp SA
# @author Simone Orsi <simahawk@gmail.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).
{
    "name": "EDI Stock Picking Batch",
    "summary": "Plug the batches of transfers into the EDI framework",
    "version": "19.0.1.0.0",
    "development_status": "Beta",
    "category": "EDI",
    "license": "LGPL-3",
    "author": "Camptocamp, Odoo Community Association (OCA)",
    "maintainers": ["simahawk"],
    "website": "https://github.com/OCA/edi-framework",
    "depends": [
        "edi_core_oca",
        "stock_picking_batch",
    ],
    "data": [
        "views/stock_picking_batch.xml",
    ],
}
