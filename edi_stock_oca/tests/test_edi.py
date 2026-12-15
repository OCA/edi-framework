# Copyright 2022 Creu Blanca
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).
from unittest import mock

from odoo.tests.common import TransactionCase

from odoo.addons.edi_core_oca.tests.common import EDIBackendTestMixin
from odoo.addons.edi_core_oca.utils import EDIExchangeActionResult


class TestStockPickingEDI(TransactionCase, EDIBackendTestMixin):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._setup_env()
        cls._setup_records()
        cls.exc_type_out = cls._create_exchange_type(
            name="Test transfer output",
            code="test_transfer_output",
            direction="output",
            exchange_file_ext="txt",
            exchange_filename_pattern="{record_name}-{type.code}-{dt}",
        )
        cls.edi_conf = cls.env["edi.configuration"].create(
            {
                "name": "Transfer state change",
                "type_id": cls.exc_type_out.id,
                "backend_id": cls.backend.id,
                "model_id": cls.env.ref("stock.model_stock_picking").id,
                "trigger_id": cls.env.ref(
                    "edi_stock_oca.edi_conf_trigger_stock_picking_state_change"
                ).id,
                "snippet_do": (
                    "if record.state in ('done', 'cancel', 'assigned'):\n"
                    "  record._edi_send_via_edi(conf.type_id)"
                ),
            }
        )
        cls.partner.edi_stock_picking_conf_ids = cls.edi_conf
        cls.warehouse = cls.env["stock.warehouse"].search([], limit=1)
        cls.stock_location = cls.warehouse.lot_stock_id
        cls.supplier_location = cls.env.ref("stock.stock_location_suppliers")
        cls.picking_type = cls.env["stock.picking.type"].create(
            {
                "name": "Test Picking Type",
                "sequence_code": "TPT",
                "code": "internal",
                "default_location_src_id": cls.supplier_location.id,
                "default_location_dest_id": cls.stock_location.id,
            }
        )
        cls.product = cls.env["product.product"].create(
            {"name": "Product 1", "default_code": "1234567"}
        )

    def _create_picking(self, partner=None):
        partner = partner or self.partner
        picking = self.env["stock.picking"].create(
            {
                "partner_id": partner.id,
                "picking_type_id": self.picking_type.id,
                "location_id": self.supplier_location.id,
                "location_dest_id": self.stock_location.id,
            }
        )
        move = self.env["stock.move"].create(
            {
                "product_id": self.product.id,
                "product_uom_qty": 1,
                "product_uom": self.product.uom_id.id,
                "picking_id": picking.id,
                "location_id": self.supplier_location.id,
                "location_dest_id": self.stock_location.id,
            }
        )
        move.move_line_ids.quantity = 4
        return picking

    def _mock_generate(self, exc_rec):
        result = f"TRANSFER STATE {exc_rec.record.state}"
        return EDIExchangeActionResult.from_result(result)

    def _patch_exchange(self):
        """Patch the generation (content: the state of the transfer) and the send."""
        patchers = [
            mock.patch(
                "odoo.addons.edi_core_oca.models.edi_backend.EDIBackend._validate_data"
            ),
            mock.patch(
                "odoo.addons.edi_core_oca.models.edi_backend.EDIBackend._exchange_send"
            ),
        ]
        generate = mock.patch(
            "odoo.addons.edi_core_oca.models.edi_backend.EDIBackend._exchange_generate",
            side_effect=self._mock_generate,
        )
        for patcher in [*patchers, generate]:
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_picking_cancel_flow(self):
        """A configuration of the partner runs when the transfer is cancelled."""
        self._patch_exchange()
        picking = self._create_picking()
        self.assertFalse(picking.exchange_record_ids)
        picking.action_confirm()
        record1 = picking.exchange_record_ids
        self.assertEqual(len(record1), 1)
        self.assertEqual(record1.type_id, self.exc_type_out)
        self.assertEqual(record1._get_file_content(), "TRANSFER STATE assigned")
        picking.action_cancel()
        self.assertEqual(len(picking.exchange_record_ids), 2)
        record2 = picking.exchange_record_ids - record1
        self.assertEqual(record2.type_id, self.exc_type_out)
        self.assertEqual(record2._get_file_content(), "TRANSFER STATE cancel")

    def test_picking_done_flow(self):
        """A configuration of the partner runs when the transfer is done."""
        self._patch_exchange()
        picking = self._create_picking()
        picking.action_confirm()
        record1 = picking.exchange_record_ids
        self.assertEqual(len(record1), 1)
        picking.button_validate()
        self.assertEqual(len(picking.exchange_record_ids), 2)
        record2 = picking.exchange_record_ids - record1
        self.assertEqual(record2.type_id, self.exc_type_out)
        self.assertEqual(record2._get_file_content(), "TRANSFER STATE done")

    def test_no_configuration(self):
        """A transfer of a partner without configuration exchanges nothing."""
        self._patch_exchange()
        other = self.env["res.partner"].create({"name": "No EDI conf"})
        picking = self._create_picking(partner=other)
        picking.action_confirm()
        picking.button_validate()
        self.assertFalse(picking.exchange_record_ids)
