# Copyright 2026 Camptocamp SA
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
import base64

from odoo.addons.edi_core_oca.tests.common import EDIBackendCommonTestCase


class TestEDIWebserviceCoreBase(EDIBackendCommonTestCase):
    @classmethod
    def _setup_records(cls):  # pylint:disable=missing-return
        super()._setup_records()
        cls.ws_backend = cls.env["webservice.backend"].create(
            {
                "name": "Demo backend",
                "tech_name": "edi_demo_ws",
                "protocol": "http",
                "url": "https://foo.test/{endpoint}",
                "content_type": "application/xml",
                "auth_type": "none",
            }
        )
        cls.backend.webservice_backend_id = cls.ws_backend
        cls.filedata = base64.b64encode(b"This is a simple file")
        vals = {
            "model": cls.partner._name,
            "res_id": cls.partner.id,
            "exchange_file": cls.filedata,
        }
        cls.record = cls.backend.create_record("test_csv_output", vals)
        cls.record.type_id.send_model_id = cls.env.ref(
            "edi_webservice_core_oca.model_edi_webservice_send"
        )
