# Copyright 2020 ACSONE
# @author: Simone Orsi <simahawk@gmail.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

from odoo.exceptions import UserError
from odoo.orm.model_classes import add_to_registry
from odoo.tools import mute_logger

from ..utils import EDIExchangeActionResult
from .common import EDIBackendCommonTestCase

LOGGERS = (
    "odoo.addons.edi_core_oca.models.edi_backend",
    "odoo.addons.queue_job.delay",
    "odoo.addons.edi_exchange_template_oca.models.edi_backend",
)


class EDIBackendTestCronCase(EDIBackendCommonTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner2 = cls.env["res.partner"].create({"name": "EDI EXC TEST 2"})
        cls.partner3 = cls.env["res.partner"].create({"name": "EDI EXC TEST 3"})
        cls.record1 = cls.backend.create_record(
            "test_csv_output", {"model": cls.partner._name, "res_id": cls.partner.id}
        )
        cls.record2 = cls.backend.create_record(
            "test_csv_output", {"model": cls.partner._name, "res_id": cls.partner2.id}
        )
        cls.record3 = cls.backend.create_record(
            "test_csv_output", {"model": cls.partner._name, "res_id": cls.partner3.id}
        )
        cls.records = cls.record1 + cls.record1 + cls.record3

    @classmethod
    def _setup_records(cls):  # pylint:disable=missing-return
        super()._setup_records()
        # Load fake models ->/
        from .fake_models import EdiTestExecution

        add_to_registry(cls.registry, EdiTestExecution)
        cls.registry._setup_models__(cls.env.cr, ["edi.framework.test.execution"])
        cls.registry.init_models(
            cls.env.cr, ["edi.framework.test.execution"], {"models_to_check": True}
        )
        cls.addClassCleanup(cls.registry.__delitem__, "edi.framework.test.execution")
        cls.ExecutionAbstractModel = cls.env["edi.framework.test.execution"]
        cls.model = cls.env["ir.model"]._get("edi.framework.test.execution")
        cls.exchange_type_out.generate_model_id = cls.model
        cls.exchange_type_out.send_model_id = cls.model
        cls.exchange_type_out.output_validate_model_id = cls.model

    def setUp(self):
        super().setUp()
        self.ExecutionAbstractModel.reset_faked("generate")
        self.ExecutionAbstractModel.reset_faked("send")
        self.ExecutionAbstractModel.reset_faked("check")

    @mute_logger(*LOGGERS)
    def test_check_state_logged(self):
        """Each check of a sent exchange is logged on it.

        Scenario:
            1. Give the output type a checker, and mark an exchange as sent.
            2. Run the cron, the service answering the exchange is done.
        Expected:
            - A note on the exchange says it was checked, and its new state.
        """
        self.exchange_type_out.write(
            {"check_model_id": self.model.id, "log_state_check": True}
        )
        self.record1.edi_exchange_state = "output_sent"
        self.backend.with_context(
            fake_update_values={"edi_exchange_state": "output_sent_and_processed"}
        )._cron_check_output_exchange_sync(skip_sent=False)
        self.assertIn("Exchange state checked", self.record1.message_ids[0].body)
        self.assertIn("Sent and processed", self.record1.message_ids[0].body)

    @mute_logger(*LOGGERS)
    def test_check_state_logged_message(self):
        """The message the checker returns is logged on the exchange."""
        self.exchange_type_out.write(
            {"check_model_id": self.model.id, "log_state_check": True}
        )
        self.record1.edi_exchange_state = "output_sent_and_error"
        self.backend.with_context(
            fake_output=EDIExchangeActionResult(message="Rejected: wrong IBAN")
        )._cron_check_output_exchange_sync()
        self.assertIn("Rejected: wrong IBAN", self.record1.message_ids[0].body)

    @mute_logger(*LOGGERS)
    def test_check_state_not_logged_by_default(self):
        """Checks are not logged unless the exchange type asks for it."""
        self.exchange_type_out.check_model_id = self.model
        self.assertFalse(self.exchange_type_out.log_state_check)
        self.record1.edi_exchange_state = "output_sent"
        messages_before = self.record1.message_ids
        self.backend.with_context(
            fake_update_values={"edi_exchange_state": "output_sent_and_processed"}
        )._cron_check_output_exchange_sync(skip_sent=False)
        self.assertEqual(self.record1.message_ids, messages_before)

    @mute_logger(*LOGGERS)
    def test_exchange_generate_new_no_auto(self):
        # No content ready to be sent, no auto-generate, nothing happens
        for rec in self.records:
            self.assertEqual(rec.edi_exchange_state, "new")
        self.backend._cron_check_output_exchange_sync()
        for rec in self.records:
            self.assertEqual(rec.edi_exchange_state, "new")

    @mute_logger(*LOGGERS)
    def test_exchange_generate_new_auto_skip_send(self):
        self.exchange_type_out.exchange_file_auto_generate = True
        # No content ready to be sent, will get the content but not send it
        for rec in self.records:
            self.assertEqual(rec.edi_exchange_state, "new")
        self.backend._cron_check_output_exchange_sync(skip_send=True)
        for rec in self.records:
            self.assertEqual(rec.edi_exchange_state, "output_pending")
            self.assertTrue(
                self.ExecutionAbstractModel.check_called_for(rec, "generate")
            )
            self.assertEqual(
                rec._get_file_content(), self.ExecutionAbstractModel._call_key(rec)
            )
            # TODO: test better?
            self.assertFalse(rec.ack_exchange_id)

    def _test_generate_new_auto_send(self, records):
        for rec in records:
            self.assertEqual(rec.edi_exchange_state, "output_sent")
            self.assertTrue(
                self.ExecutionAbstractModel.check_called_for(rec, "generate")
            )
            self.assertEqual(
                rec._get_file_content(), self.ExecutionAbstractModel._call_key(rec)
            )
            self.assertTrue(self.ExecutionAbstractModel.check_called_for(rec, "send"))

    @mute_logger(*LOGGERS)
    def test_exchange_generate_new_auto_send(self):
        self.exchange_type_out.exchange_file_auto_generate = True
        # No content ready to be sent, will get the content and send it
        for rec in self.records:
            self.assertEqual(rec.edi_exchange_state, "new")
        self.backend._cron_check_output_exchange_sync()
        self._test_generate_new_auto_send(self.records)

    @mute_logger(*LOGGERS)
    def test_exchange_generate_new_quick_exec_skip_cron(self):
        self.exchange_type_out.exchange_file_auto_generate = True
        self.exchange_type_out.quick_exec = True
        for rec in self.records:
            self.assertEqual(rec.edi_exchange_state, "new")
        # Records w/ quick exec should be skipped by the cron
        self.backend._cron_check_output_exchange_sync()
        for rec in self.records:
            self.assertEqual(rec.edi_exchange_state, "new")

    @mute_logger(*LOGGERS)
    def test_exchange_generate_output_ready_auto_send(self):
        # No content ready to be sent, will get the content and send it
        self.exchange_type_out.check_model_id = self.model
        for rec in self.records:
            self.assertEqual(rec.edi_exchange_state, "new")
        self.record1._set_file_content("READY")
        self.record1.edi_exchange_state = "output_sent"
        self.backend.with_context(
            fake_update_values={"edi_exchange_state": "output_sent_and_processed"}
        )._cron_check_output_exchange_sync(skip_sent=False)
        for rec in self.records - self.record1:
            self.assertEqual(rec.edi_exchange_state, "new")
        self.assertEqual(self.record1.edi_exchange_state, "output_sent_and_processed")
        self.assertTrue(
            self.ExecutionAbstractModel.check_not_called_for(self.record1, "generate")
        )
        self.assertTrue(
            self.ExecutionAbstractModel.check_not_called_for(self.record1, "send")
        )
        self.assertTrue(
            self.ExecutionAbstractModel.check_called_for(self.record1, "check")
        )

    @mute_logger(*LOGGERS)
    def test_action_check_state(self):
        """A sent exchange can be checked from its form.

        Scenario:
            1. Give the output type a checker, and mark an exchange as sent.
            2. Check it from the form, the service answering it is done.
        Expected:
            - Only the checker runs, nothing is generated or sent.
            - The exchange is sent and processed.
        """
        self.exchange_type_out.check_model_id = self.model
        self.record1.edi_exchange_state = "output_sent"
        self.assertTrue(self.record1.external_state_checkable)
        self.record1.with_context(
            fake_update_values={"edi_exchange_state": "output_sent_and_processed"}
        ).action_exchange_check_state()
        self.assertEqual(self.record1.edi_exchange_state, "output_sent_and_processed")
        self.assertTrue(
            self.ExecutionAbstractModel.check_called_for(self.record1, "check")
        )
        self.assertTrue(
            self.ExecutionAbstractModel.check_not_called_for(self.record1, "generate")
        )
        self.assertTrue(
            self.ExecutionAbstractModel.check_not_called_for(self.record1, "send")
        )

    def test_external_state_not_checkable(self):
        """The state cannot be checked without a checker, or once processed."""
        self.exchange_type_out.check_model_id = False
        self.record1.edi_exchange_state = "output_sent"
        self.assertFalse(self.record1.external_state_checkable)
        self.exchange_type_out.check_model_id = self.model
        self.record1.edi_exchange_state = "output_sent_and_processed"
        self.assertFalse(self.record1.external_state_checkable)
        with self.assertRaisesRegex(UserError, "cannot be checked"):
            self.record1.action_exchange_check_state()
