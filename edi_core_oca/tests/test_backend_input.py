# Copyright 2020 ACSONE
# @author: Simone Orsi <simahawk@gmail.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

from odoo_test_helper import FakeModelLoader
from psycopg2 import OperationalError

from .common import EDIBackendCommonTestCase


class EDIBackendTestInputCase(EDIBackendCommonTestCase):
    @classmethod
    def _setup_context(cls):
        return dict(
            super()._setup_context(),
            _edi_receive_break_on_error=True,
            _edi_process_break_on_error=True,
        )

    def setUp(self):
        super().setUp()
        self.loader = FakeModelLoader(self.env, self.__module__)
        self.loader.backup_registry()
        from .fake_models import EdiTestExecution

        self.loader.update_registry((EdiTestExecution,))
        self.ExecutionAbstractModel = self.env["edi.framework.test.execution"]
        self.model = self.env["ir.model"].search(
            [("model", "=", "edi.framework.test.execution")]
        )
        self.exchange_type_in.receive_model_id = self.model
        self.exchange_type_in.process_model_id = self.model
        self.exchange_type_in.input_validate_model_id = self.model
        vals = {
            "model": self.partner._name,
            "res_id": self.partner.id,
        }
        self.record = self.backend.create_record("test_csv_input", vals)
        self.ExecutionAbstractModel.reset_faked("receive")
        self.ExecutionAbstractModel.reset_faked("process")

    def test_input_sync_receives_and_processes_in_one_pass(self):
        """A record the scheduled action receives is processed by the same run.

        Scenario:
            1. A record is waiting to be received.
            2. Run the input sync once.
        Expected:
            - It is received and then processed, without waiting for the
              scheduled action to come round again.
        """
        self.record.edi_exchange_state = "input_pending"

        self.backend.with_context(fake_output="yeah!")._check_input_exchange_sync()

        self.assertTrue(
            self.ExecutionAbstractModel.check_called_for(self.record, "receive")
        )
        self.assertTrue(
            self.ExecutionAbstractModel.check_called_for(self.record, "process")
        )
        self.assertRecordValues(
            self.record, [{"edi_exchange_state": "input_processed"}]
        )

    def tearDown(self):
        self.loader.restore_registry()
        super().tearDown()

    def test_receive_record_nothing_todo(self):
        self.backend.with_context(fake_output="yeah!").exchange_receive(self.record)
        self.assertEqual(self.record._get_file_content(), "")
        self.assertRecordValues(self.record, [{"edi_exchange_state": "new"}])

    def test_receive_record(self):
        self.record.edi_exchange_state = "input_pending"
        self.backend.with_context(fake_output="yeah!").exchange_receive(self.record)
        self.assertEqual(self.record._get_file_content(), "yeah!")
        self.assertRecordValues(self.record, [{"edi_exchange_state": "input_received"}])

    def test_receive_no_allow_empty_file_record(self):
        self.record.edi_exchange_state = "input_pending"
        self.backend.with_context(
            fake_output="", _edi_receive_break_on_error=False
        ).exchange_receive(self.record)
        # Check the record
        msg = (
            "Empty files are not allowed for exchange type "
            f"{self.exchange_type_in.name} ({self.exchange_type_in.code})"
        )
        self.assertEqual(msg, self.record.exchange_error)
        self.assertIn(msg, self.record.exchange_error_traceback)
        self.assertEqual(self.record._get_file_content(), "")
        self.assertRecordValues(
            self.record, [{"edi_exchange_state": "input_receive_error"}]
        )

    def test_receive_no_allow_empty_file_triggers_notify_error(self):
        self.record.edi_exchange_state = "input_pending"
        conf = self._make_global_error_conf(self.record.type_id)
        self.backend.with_context(
            fake_output="", _edi_receive_break_on_error=False
        ).exchange_receive(self.record)
        # The error event must fire so downstream notifications (e.g.
        # edi_notification_oca activities) are triggered.
        self.assertEqual(conf.description, "error-event-fired")

    def test_receive_allow_empty_file_record(self):
        self.record.edi_exchange_state = "input_pending"
        self.record.type_id.allow_empty_files_on_receive = True
        self.backend.with_context(
            fake_output="", _edi_receive_break_on_error=False
        ).exchange_receive(self.record)
        # Check the record
        self.assertEqual(self.record._get_file_content(), "")
        self.assertRecordValues(self.record, [{"edi_exchange_state": "input_received"}])

    def test_receive_record_with_operational_error(self):
        self.record.edi_exchange_state = "input_pending"
        with self.assertRaises(OperationalError):
            self.backend.with_context(
                test_break_receive=OperationalError("SQL error")
            ).exchange_receive(self.record)
        self.assertRecordValues(self.record, [{"edi_exchange_state": "input_pending"}])
        self.assertFalse(self.record.exchange_error)
