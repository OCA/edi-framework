# Copyright 2026 Camptocamp SA
# @author Simone Orsi <simahawk@gmail.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).
from odoo.fields import Command
from odoo.tests.common import TransactionCase

from odoo.addons.edi_core_oca.tests.common import EDIBackendTestMixin


class TestStockPickingBatch(TransactionCase, EDIBackendTestMixin):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._setup_env()
        cls._setup_records()
        warehouse = cls.env["stock.warehouse"].search([], limit=1)
        picking_type = warehouse.out_type_id
        product = cls.env["product.product"].create({"name": "Batch product"})
        cls.picking = cls.env["stock.picking"].create(
            {
                "picking_type_id": picking_type.id,
                "move_ids": [
                    Command.create(
                        {
                            "product_id": product.id,
                            "product_uom_qty": 1,
                            "product_uom": product.uom_id.id,
                            "location_id": picking_type.default_location_src_id.id,
                            "location_dest_id": (
                                picking_type.default_location_dest_id.id
                            ),
                        }
                    )
                ],
            }
        )
        cls.picking.action_confirm()
        cls.batch = cls.env["stock.picking.batch"].create(
            {
                "picking_type_id": picking_type.id,
                "picking_ids": [Command.set(cls.picking.ids)],
            }
        )

    def test_batch_is_edi_consumer(self):
        """A batch gets the exchange records of the EDI consumers."""
        self.assertFalse(self.batch.exchange_record_ids)
        self.assertEqual(self.batch.exchange_record_count, 0)
        record = self.batch._edi_create_exchange_record(self.exchange_type_out)
        self.assertEqual(self.batch.exchange_record_ids, record)
        self.assertEqual(self.batch.exchange_record_count, 1)

    def test_form_view(self):
        """The form of the batch has the EDI button and tab."""
        view = self.env["stock.picking.batch"].get_view(view_type="form")
        self.assertIn("action_view_edi_records", view["arch"])
        self.assertIn("edi_disable_auto", view["arch"])
