# Copyright 2020 ACSONE
# @author: Simone Orsi <simahawk@gmail.com>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from unittest import mock

from requests.exceptions import ConnectionError as ReqConnectionError

from odoo.addons.queue_job.exception import RetryableJobError
from odoo.addons.queue_job.job import Job
from odoo.addons.queue_job.tests.common import JobMixin

from .common import EDIBackendCommonTestCase


class EDIBackendTestJobsCase(EDIBackendCommonTestCase, JobMixin):
    @classmethod
    def _setup_context(cls):
        return dict(super()._setup_context(), queue_job__no_delay=None)

    def _get_related_jobs(self, record):
        # Use domain in action to find all related jobs
        record.ensure_one()
        action = record.action_view_related_queue_jobs()
        return self.env["queue.job"].search(action["domain"])

    def test_output(self):
        job_counter = self.job_counter()
        vals = {
            "model": self.partner._name,
            "res_id": self.partner.id,
        }
        record = self.backend.create_record("test_csv_output", vals)
        self.assertEqual(record.edi_exchange_state, "new")
        job = self.backend.with_delay().exchange_generate(record)
        created = job_counter.search_created()
        self.assertEqual(len(created), 1)
        self.assertEqual(
            created.name, "Generate output content for given exchange record."
        )
        # Check related jobs
        self.assertEqual(created, self._get_related_jobs(record))
        with mock.patch.object(
            type(self.backend), "_exchange_generate"
        ) as mocked_generate, mock.patch.object(
            type(self.backend), "_validate_data"
        ) as mocked_validate:
            mocked_generate.return_value = "filecontent"
            mocked_validate.return_value = None
            res = job.perform()
            self.assertEqual(res, "Exchange data generated")
            self.assertEqual(record.edi_exchange_state, "output_pending")
        job = self.backend.with_delay().exchange_send(record)
        created = job_counter.search_created()
        with mock.patch.object(type(self.backend), "_exchange_send") as mocked:
            mocked.return_value = "ok"
            res = job.perform()
            self.assertEqual(res, "Exchange sent")
            self.assertEqual(record.edi_exchange_state, "output_sent")
        self.assertEqual(created[0].name, "Send exchange file.")
        # Check related jobs
        record.invalidate_recordset()
        self.assertEqual(created, self._get_related_jobs(record))

    def test_output_fail_retry(self):
        job_counter = self.job_counter()
        vals = {
            "model": self.partner._name,
            "res_id": self.partner.id,
            "edi_exchange_state": "output_pending",
        }
        record = self.backend.create_record("test_csv_output", vals)
        record._set_file_content("ABC")
        job = self.backend.with_delay().exchange_send(record)
        job_counter.search_created()
        with mock.patch.object(type(self.backend), "_exchange_send") as mocked:
            mocked.side_effect = ReqConnectionError("Connection broken")
            with self.assertRaises(RetryableJobError):
                job.perform()

    def test_input(self):
        job_counter = self.job_counter()
        vals = {
            "model": self.partner._name,
            "res_id": self.partner.id,
        }
        record = self.backend.create_record("test_csv_input", vals)
        job = self.backend.with_delay().exchange_receive(record)
        created = job_counter.search_created()
        self.assertEqual(len(created), 1)
        self.assertEqual(created.name, "Retrieve an incoming document.")
        # Check related jobs
        self.assertEqual(created, self._get_related_jobs(record))
        with mock.patch.object(
            type(self.backend), "_exchange_receive"
        ) as mocked_receive, mock.patch.object(
            type(self.backend), "_validate_data"
        ) as mocked_validate:
            mocked_receive.return_value = "filecontent"
            mocked_validate.return_value = None
            res = job.perform()
            # the state is not input_pending hence there's nothing to do
            self.assertEqual(res, "Nothing to do. Likely already received.")
            record.edi_exchange_state = "input_pending"
            res = job.perform()
            # the state is not input_pending hence there's nothing to do
            self.assertEqual(res, "Exchange received successfully")
            self.assertEqual(record.edi_exchange_state, "input_received")
        job = self.backend.with_delay().exchange_process(record)
        created = job_counter.search_created()
        self.assertEqual(created[0].name, "Process an incoming document.")

    def test_input_processed_error(self):
        vals = {
            "model": self.partner._name,
            "res_id": self.partner.id,
            "edi_exchange_state": "input_received",
        }
        record = self.backend.create_record("test_csv_input", vals)
        record._set_file_content("ABC")
        # Process `input_received` records
        job_counter = self.job_counter()
        self.backend._check_input_exchange_sync()
        created = job_counter.search_created()
        # Create job
        self.assertEqual(len(created), 1)
        record.edi_exchange_state = "input_processed_error"
        # Don't re-process `input_processed_error` records
        self.backend._check_input_exchange_sync()
        new_created = job_counter.search_created() - created
        # Should not create new job
        self.assertEqual(len(new_created), 0)
        # Check related jobs
        record.invalidate_recordset()
        self.assertEqual(created, self._get_related_jobs(record))

    def _make_output_record(self):
        vals = {
            "model": self.partner._name,
            "res_id": self.partner.id,
        }
        return self.backend.create_record("test_csv_output", vals)

    def test_on_fail_job(self):
        record = self._make_output_record()
        self.assertEqual(record.edi_exchange_state, "new")
        job = record.with_delay().action_exchange_generate()
        exc_vals = {
            "exc_info": "Dummy traceback",
            "exc_name": "Dummy exception",
            "exc_message": "Dummy message",
        }
        job.on_fail(exc_vals)
        self.assertEqual(record.edi_exchange_state, "validate_error")
        self.assertEqual(
            record.exchange_error,
            ": ".join([exc_vals["exc_name"], exc_vals["exc_message"]]),
        )
        self.assertEqual(record.exchange_error_traceback, exc_vals["exc_info"])

    def test_on_fail_job_states(self):
        record = self._make_output_record()
        exc_vals = {
            "exc_info": "Dummy traceback",
            "exc_name": "Dummy exception",
            "exc_message": "Dummy message",
        }
        record.with_delay().action_exchange_send().on_fail(exc_vals)
        self.assertEqual(record.edi_exchange_state, "output_error_on_send")
        input_record = self.backend.create_record(
            "test_csv_input",
            {
                "model": self.partner._name,
                "res_id": self.partner.id,
                "edi_exchange_state": "input_pending",
            },
        )
        input_record.with_delay().action_exchange_receive().on_fail(exc_vals)
        self.assertEqual(input_record.edi_exchange_state, "input_receive_error")
        input_record.with_delay().action_exchange_process().on_fail(exc_vals)
        self.assertEqual(input_record.edi_exchange_state, "input_processed_error")

    def test_on_fail_job_non_string_message(self):
        # The message is the first argument of the exception, which is the
        # errno for an OSError, or may be missing altogether.
        record = self._make_output_record()
        job = record.with_delay().action_exchange_generate()
        job.on_fail(
            {
                "exc_info": "Dummy traceback",
                "exc_name": "PermissionError",
                "exc_message": 13,
            }
        )
        self.assertEqual(record.edi_exchange_state, "validate_error")
        self.assertEqual(record.exchange_error, "PermissionError: 13")
        job.on_fail(
            {
                "exc_info": "Dummy traceback",
                "exc_name": "JobFoundDead",
                "exc_message": None,
            }
        )
        self.assertEqual(record.exchange_error, "JobFoundDead")
        job.on_fail(
            {
                "exc_info": "Dummy traceback",
                "exc_name": None,
                "exc_message": "Something went wrong",
            }
        )
        self.assertEqual(record.exchange_error, "Something went wrong")

    def test_on_fail_job_stops_output_sync(self):
        record = self._make_output_record()
        record.type_id.exchange_file_auto_generate = True
        exc_vals = {"exc_info": "tb", "exc_name": "ValidationError", "exc_message": "m"}
        job_counter = self.job_counter()
        self.backend._check_output_exchange_sync(skip_send=True)
        generate_job = job_counter.search_created()
        self.assertEqual(len(generate_job), 1)
        # A failed generate leaves the record in "new": the next sync retries it
        generate_job.state = "failed"
        self.backend._check_output_exchange_sync(skip_send=True)
        generate_job = job_counter.search_created() - generate_job
        self.assertEqual(len(generate_job), 1)
        generate_job.state = "failed"
        Job.load(self.env, generate_job.uuid).on_fail(exc_vals)
        self.assertEqual(record.edi_exchange_state, "validate_error")
        created_before = job_counter.search_created()
        self.backend._check_output_exchange_sync(skip_send=True)
        self.assertEqual(job_counter.search_created(), created_before)
