# Copyright 2026 Camptocamp SA
# @author Simone Orsi <simahawk@gmail.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

from odoo.orm.model_classes import add_to_registry
from odoo.tests.common import TransactionCase


class TrackingTestCase(TransactionCase):
    """Register the test consumer model, with a tracking exchange type."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls._setup_fake_models()
        cls.consumer_model = cls.env["edi.exchange.tracking.consumer.test"]
        cls.tracking_model = cls.env["edi.exchange.tracking"]
        cls.record = cls.consumer_model.create({"name": "Record 1"})
        cls.other_record = cls.consumer_model.create({"name": "Record 2"})
        cls.backend_type = cls.env["edi.backend.type"].create(
            {"name": "Test tracking", "code": "test_edi_exchange_tracking_oca"}
        )
        cls.backend = cls.env["edi.backend"].create(
            {"name": "Test tracking", "backend_type_id": cls.backend_type.id}
        )
        cls.exchange_type = cls._create_type("output", track_payload=True)
        # The test model has no access rules: let the internal users read it
        cls.env["ir.model.access"].create(
            {
                "name": "edi.exchange.tracking.consumer.test",
                "model_id": cls.env["ir.model"]._get(cls.consumer_model._name).id,
                "group_id": cls.env.ref("base.group_user").id,
                "perm_read": True,
            }
        )

    @classmethod
    def _setup_fake_models(cls):
        """Add the test consumer model to the registry, removed on cleanup."""
        from .fake_models import EdiExchangeTrackingConsumerTest

        model_name = EdiExchangeTrackingConsumerTest._name
        add_to_registry(cls.registry, EdiExchangeTrackingConsumerTest)
        cls.registry._setup_models__(cls.env.cr, [model_name])
        cls.registry.init_models(cls.env.cr, [model_name], {"models_to_check": True})
        cls.addClassCleanup(cls.registry.__delitem__, model_name)

    @classmethod
    def _create_type(cls, direction, **vals):
        """Return a new exchange type of the test backend."""
        count = cls.env["edi.exchange.type"].search_count([])
        code = f"test_edi_exchange_tracking_{direction}_{count}"
        if direction == "output":
            vals.setdefault(
                "send_model_id",
                cls.env["ir.model"].search([("is_edi_sender", "=", True)], limit=1).id,
            )
        if direction == "input":
            vals.setdefault(
                "process_model_id",
                cls.env["ir.model"]
                .search([("is_edi_processor", "=", True)], limit=1)
                .id,
            )
        return cls.env["edi.exchange.type"].create(
            {
                "name": code,
                "code": code,
                "direction": direction,
                "backend_id": cls.backend.id,
                "backend_type_id": cls.backend_type.id,
                **vals,
            }
        )

    def _exchange(self, exchange_type=None, record=None):
        """Return a new exchange record of the record, in state new."""
        record = record or self.record
        exchange_type = exchange_type or self.exchange_type
        return self.backend.create_record(
            exchange_type.code, {"model": record._name, "res_id": record.id}
        )

    def _trackings(self, record=None):
        """Return the trackings of the record."""
        record = record or self.record
        return self.tracking_model.search(
            [("model", "=", record._name), ("res_id", "=", record.id)]
        )
