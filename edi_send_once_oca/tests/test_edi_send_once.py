# Copyright 2026 Camptocamp SA
# @author Simone Orsi <simahawk@gmail.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from unittest import mock

from odoo.exceptions import AccessError
from odoo.orm.model_classes import add_to_registry
from odoo.tests import tagged
from odoo.tests.common import TransactionCase, new_test_user

ALREADY_EXPORTED = "This record was already exported"


@tagged("post_install", "-at_install")
class TestEdiSendOnce(TransactionCase):
    """The records of the exchange types sent only once are exported only once."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        from .fake_models import EdiSendOnceConsumerTest

        add_to_registry(cls.registry, EdiSendOnceConsumerTest)
        cls.registry._setup_models__(cls.env.cr, ["edi.send.once.consumer.test"])
        cls.registry.init_models(
            cls.env.cr,
            ["edi.send.once.consumer.test"],
            {"models_to_check": True},
        )
        cls.addClassCleanup(cls.registry.__delitem__, "edi.send.once.consumer.test")
        cls.sender_model = cls.env["ir.model"].search(
            [("is_edi_sender", "=", True)], limit=1
        )
        cls.backend_type = cls.env["edi.backend.type"].create(
            {"name": "Test send once", "code": "test_edi_send_once_oca"}
        )
        cls.backend = cls.env["edi.backend"].create(
            {"name": "Test send once", "backend_type_id": cls.backend_type.id}
        )
        cls.exchange_type = cls.env["edi.exchange.type"].create(
            {
                "name": "Test send once export",
                "code": "test_edi_send_once_oca_export",
                "send_once": True,
                "backend_id": cls.backend.id,
                "backend_type_id": cls.backend_type.id,
                "direction": "output",
                "send_model_id": cls.sender_model.id,
            }
        )
        cls.handler = cls.env[cls.sender_model.model]
        cls.record = cls.env["edi.send.once.consumer.test"].create({"name": "Test"})

    def _pending(self, exchange_type=None, record=None):
        """Return a new exchange of the record, ready to be sent."""
        record = record or self.record
        exchange_type = exchange_type or self.exchange_type
        exchange_record = self.env["edi.exchange.record"].create(
            {
                "type_id": exchange_type.id,
                "backend_id": self.backend.id,
                "model": record._name,
                "res_id": record.id,
            }
        )
        exchange_record._set_file_content("{}")
        exchange_record.edi_exchange_state = "output_pending"
        return exchange_record

    def _send(self, exchange_record):
        """Send `exchange_record` with a handler that does nothing."""
        with mock.patch.object(type(self.handler), "send", return_value="ok"):
            return self.backend.exchange_send(exchange_record)

    def _type(self, code, **vals):
        """Return a copy of the exchange type with `vals`."""
        return self.exchange_type.copy({"code": code, **vals})

    def _assert_refused(self, exchange_record):
        self.assertEqual(exchange_record.edi_exchange_state, "output_error_on_send")
        self.assertEqual(exchange_record.exchange_error, ALREADY_EXPORTED)

    def test_default_is_not_once(self):
        """Sending only once is opt-in on the exchange type."""
        exchange_type = self._type(
            "test_edi_send_once_oca_default", send_once=False, track_exchange=False
        )
        self.assertFalse(exchange_type.send_once)
        self.assertFalse(exchange_type.send_once_same_type)

    def test_send_once_tracks_the_exchanges(self):
        """The exchanges of a type sent only once are tracked."""
        self.assertTrue(self.exchange_type.track_exchange)
        exchange_type = self._type(
            "test_edi_send_once_oca_free", send_once=False, track_exchange=False
        )
        self.assertFalse(exchange_type.track_exchange)

    def test_sent_marks_the_record_exported(self):
        """The record is exported, with a date, when the exchange is sent."""
        exchange_record = self.record._edi_create_exchange_record(self.exchange_type)
        self.assertFalse(self.record.edi_exported)
        self.assertFalse(self.record.edi_exported_on)
        for state in ("output_sent", "output_sent_and_processed"):
            self.record.edi_tracking_ids.unlink()
            self.record._edi_tracking_invalidate()
            self.assertFalse(self.record.edi_exported, state)
            exchange_record.edi_exchange_state = state
            self.assertTrue(self.record.edi_exported, state)
            self.assertTrue(self.record.edi_exported_on, state)

    def test_not_sent_does_not_mark_the_record(self):
        """The record is not exported while the exchange is not sent."""
        exchange_record = self.record._edi_create_exchange_record(self.exchange_type)
        exchange_record.edi_exchange_state = "output_error_on_send"
        self.assertFalse(self.record.edi_exported)

    def test_not_once_does_not_mark_the_record(self):
        """An exchange of a type not tracked does not mark the record."""
        exchange_type = self._type(
            "test_edi_send_once_oca_free", send_once=False, track_exchange=False
        )
        exchange_record = self.record._edi_create_exchange_record(exchange_type)
        exchange_record.edi_exchange_state = "output_sent"
        self.assertFalse(self.record.edi_exported)

    def test_exported_survives_the_exchange_records(self):
        """The record stays exported when its exchange records are deleted."""
        exchange_record = self._pending()
        self._send(exchange_record)
        exchange_record.unlink()
        self.assertTrue(self.record.edi_exported)
        self.assertTrue(self.record.edi_exported_on)

    def test_search_exported(self):
        """The exported records are searchable."""
        other = self.env["edi.send.once.consumer.test"].create({"name": "Other"})
        self._send(self._pending())
        records = self.record | other
        model = self.env["edi.send.once.consumer.test"]
        self.assertEqual(
            model.search([("edi_exported", "=", True)]) & records, self.record
        )
        self.assertEqual(model.search([("edi_exported", "=", False)]) & records, other)
        self.assertEqual(
            model.search([("edi_exported", "!=", False)]) & records, self.record
        )

    def test_sent_states_can_be_overridden(self):
        """The states meaning that the exchange was sent are a class attribute."""
        exchange_record = self.record._edi_create_exchange_record(self.exchange_type)
        with mock.patch.dict(
            type(exchange_record)._edi_tracking_states,
            {"output": ("output_pending",)},
        ):
            exchange_record.edi_exchange_state = "output_sent"
            self.assertFalse(self.record.edi_exported)
            exchange_record.edi_exchange_state = "output_pending"
            self.assertTrue(self.record.edi_exported)

    def test_unrelated_record_is_ignored(self):
        """An exchange of a record not keeping track of its exports is ignored."""
        partner = self.env["res.partner"].create({"name": "Test send once partner"})
        exchange_record = self._pending(record=partner)
        self._send(exchange_record)
        self.assertEqual(exchange_record.edi_exchange_state, "output_sent")

    def test_send_marks_the_record_exported(self):
        """Sending the exchange marks the record as exported."""
        exchange_record = self._pending()
        self._send(exchange_record)
        self.assertEqual(exchange_record.edi_exchange_state, "output_sent")
        self.assertTrue(self.record.edi_exported)

    def test_send_refused_when_already_exported(self):
        """An exchange of a record already exported is not sent."""
        self._send(self._pending())
        exchange_record = self._pending()
        self._send(exchange_record)
        self._assert_refused(exchange_record)

    def test_second_exchange_refused_once_the_first_is_sent(self):
        """Of two pending exchanges of a record, only the first one is sent."""
        first, second = self._pending(), self._pending()
        self._send(first)
        self._send(second)
        self._assert_refused(second)

    def test_retry_after_error_is_sent(self):
        """An exchange in error on a record not exported yet is sent again."""
        exchange_record = self._pending()
        exchange_record.edi_exchange_state = "output_error_on_send"
        self._send(exchange_record)
        self.assertEqual(exchange_record.edi_exchange_state, "output_sent")

    def test_not_once_is_not_refused(self):
        """A type not sent only once is sent again."""
        exchange_type = self._type(
            "test_edi_send_once_oca_free", send_once=False, track_exchange=False
        )
        self._send(self._pending())
        exchange_record = self._pending(exchange_type)
        self._send(exchange_record)
        self.assertEqual(exchange_record.edi_exchange_state, "output_sent")

    def test_any_type_is_refused_by_default(self):
        """The export by another type sent only once refuses the record."""
        other = self._type("test_edi_send_once_oca_other")
        self._send(self._pending(other))
        exchange_record = self._pending()
        self._send(exchange_record)
        self._assert_refused(exchange_record)

    def test_same_type_only_ignores_the_other_types(self):
        """With "this exchange type only", the export by another type is ignored."""
        other = self._type("test_edi_send_once_oca_other")
        same = self._type("test_edi_send_once_oca_same", send_once_same_type=True)
        self._send(self._pending(other))
        exchange_record = self._pending(same)
        self._send(exchange_record)
        self.assertEqual(exchange_record.edi_exchange_state, "output_sent")

    def test_same_type_only_refuses_the_same_type(self):
        """With "this exchange type only", a sent exchange of the type refuses."""
        same = self._type("test_edi_send_once_oca_same", send_once_same_type=True)
        self._send(self._pending(same))
        exchange_record = self._pending(same)
        self._send(exchange_record)
        self._assert_refused(exchange_record)

    def test_same_type_only_survives_the_exchange_records(self):
        """The check of the same type does not need the exchange records."""
        same = self._type("test_edi_send_once_oca_same", send_once_same_type=True)
        sent = self._pending(same)
        self._send(sent)
        sent.unlink()
        exchange_record = self._pending(same)
        self._send(exchange_record)
        self._assert_refused(exchange_record)

    def test_same_type_only_other_record(self):
        """With "this exchange type only", the other records are not refused."""
        same = self._type("test_edi_send_once_oca_same", send_once_same_type=True)
        self._send(self._pending(same))
        other_record = self.env["edi.send.once.consumer.test"].create({"name": "Other"})
        exchange_record = self._pending(same, other_record)
        self._send(exchange_record)
        self.assertEqual(exchange_record.edi_exchange_state, "output_sent")

    def test_reset_by_the_users_allowed_to_force(self):
        """A user of the group resets the export, then the record is sent again."""
        user = new_test_user(
            self.env,
            login="test_send_once_force",
            groups="base.group_user,edi_send_once_oca.group_edi_force_send_once",
        )
        self._send(self._pending())
        self.record.with_user(user).action_edi_send_once_reset()
        self.assertFalse(self.record.edi_exported)
        self.assertFalse(self.record.edi_exported_on)
        self.assertFalse(self.record.edi_tracking_ids)
        exchange_record = self._pending()
        self._send(exchange_record)
        self.assertEqual(exchange_record.edi_exchange_state, "output_sent")

    def test_reset_refused_to_the_other_users(self):
        """A user out of the group cannot reset the export."""
        user = new_test_user(
            self.env, login="test_send_once_user", groups="base.group_user"
        )
        self._send(self._pending())
        with self.assertRaises(AccessError):
            self.record.with_user(user).action_edi_send_once_reset()
        self.assertTrue(self.record.edi_exported)

    def test_edi_managers_can_reset(self):
        """The EDI managers have the group by implication."""
        user = new_test_user(
            self.env,
            login="test_send_once_manager",
            groups="base_edi.group_edi_manager",
        )
        self.assertTrue(user.has_group("edi_send_once_oca.group_edi_force_send_once"))
