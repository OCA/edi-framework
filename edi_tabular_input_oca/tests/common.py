# Copyright 2026 Quartile (https://www.quartile.co)
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

import base64

from odoo.orm.model_classes import add_to_registry

from odoo.addons.edi_core_oca.tests.common import EDIBackendCommonTestCase

from .fake_models import EdiTabularTestHandler

HANDLER = "edi.tabular.test.handler"


class TabularInputCase(EDIBackendCommonTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        add_to_registry(cls.registry, EdiTabularTestHandler)
        cls.registry._setup_models__(cls.env.cr, [HANDLER])
        cls.registry.init_models(cls.env.cr, [HANDLER], {"models_to_check": True})
        cls.addClassCleanup(cls.registry.__delitem__, HANDLER)
        cls.exc_type = cls._create_exchange_type(
            name="Tabular",
            code="test_tabular",
            direction="input",
            process_model_id=cls.env["ir.model"]._get(HANDLER).id,
            tabular_split_column="doc",
        )

    @classmethod
    def _get_backend_type(cls):
        return cls.env["edi.backend.type"].create(
            {"name": "Tabular test", "code": "tabular_test"}
        )

    def _file(self, content, name="in.csv", **vals):
        if isinstance(content, str):
            content = content.encode()
        vals.setdefault("edi_exchange_state", "input_received")
        return self.backend.create_record(
            self.exc_type.code,
            dict(
                exchange_filename=name,
                exchange_file=base64.b64encode(content),
                **vals,
            ),
        )

    def _process(self, records):
        for record in records:
            record.action_exchange_process()

    def _partners(self, doc):
        return self.env["res.partner"].search([("ref", "=", doc)])
