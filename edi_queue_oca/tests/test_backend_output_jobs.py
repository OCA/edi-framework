# Copyright 2020 ACSONE
# Copyright 2021 Camptocamp
# @author: Simone Orsi <simahawk@gmail.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).


from unittest.mock import patch

from odoo.tests import tagged

from odoo.addons.edi_core_oca.tests.common import EDIBackendCommonTestCase
from odoo.addons.queue_job.job import Job
from odoo.addons.queue_job.tests.common import trap_jobs


@tagged("-at_install", "post_install")
class EDIBackendTestOutputJobsCase(EDIBackendCommonTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        vals = {
            "model": cls.partner._name,
            "res_id": cls.partner.id,
        }
        cls.record = cls.backend.create_record("test_csv_output", vals)
        cls.record.type_id.exchange_file_auto_generate = True

    @classmethod
    def _setup_context(cls):
        # Re-enable jobs
        return dict(super()._setup_context(), queue_job__no_delay=False)

    def test_job(self):
        with trap_jobs() as trap:
            self.backend._check_output_exchange_sync(record_ids=self.record.ids)
            trap.assert_jobs_count(2)
            trap.assert_enqueued_job(
                self.record.action_exchange_generate,
            )
            trap.assert_enqueued_job(
                self.record.action_exchange_send,
            )
            # No matter how many times we schedule jobs
            self.record.action_exchange_generate()
            self.record.action_exchange_generate()
            self.record.action_exchange_generate()
            # identity key should prevent having new jobs for same record same file
            trap.assert_jobs_count(2)
            # but if we change the content
            self.record._set_file_content("something different")
            # 1st call will schedule another job
            self.record.action_exchange_generate()
            # the 2nd one not
            self.record.action_exchange_generate()
            trap.assert_jobs_count(3)
            job = self.record.action_exchange_send()
            self.assertEqual(0, job.priority)
            trap.assert_jobs_count(4)
        # TODO: test input in the same way

    def _output_jobs(self, record):
        jobs = (
            self.env["queue.job"]
            .sudo()
            .search(
                [
                    ("model_name", "=", record._name),
                    (
                        "method_name",
                        "in",
                        ("action_exchange_generate", "action_exchange_send"),
                    ),
                ]
            )
        )
        return jobs.filtered(lambda job: record.id in job.records.ids)

    def test_sync_during_standalone_generation(self):
        # Use stored jobs: trap_jobs would hide them from the sync lookup.
        job = self.record.action_exchange_generate()
        original = job.db_record()
        job.set_started()
        job.store()
        self.assertEqual(original.state, "started")
        self.backend._check_output_exchange_sync(record_ids=self.record.ids)
        self.assertEqual(self._output_jobs(self.record), original)

        # Once the generator finishes, the next sync must send the file.
        self.record._set_file_content("generated")
        self.record.edi_exchange_state = "output_pending"
        job.set_done()
        job.store()
        self.backend._check_output_exchange_sync(record_ids=self.record.ids)
        send = self._output_jobs(self.record) - original
        self.assertEqual(len(send), 1)
        self.assertEqual(send.method_name, "action_exchange_send")

    def test_sync_with_partial_graph(self):
        # Even a pending generation alone cannot deduplicate a two-job graph.
        job = self.record.action_exchange_generate()
        self.backend._check_output_exchange_sync(record_ids=self.record.ids)
        self.assertEqual(self._output_jobs(self.record), job.db_record())
        job.set_enqueued()
        job.store()
        self.backend._check_output_exchange_sync(record_ids=self.record.ids)
        self.assertEqual(self._output_jobs(self.record), job.db_record())

    def test_sync_waiting_send_after_generation(self):
        self.backend._check_output_exchange_sync(record_ids=self.record.ids)
        jobs = self._output_jobs(self.record)
        self.assertEqual(len(jobs), 2)
        send = jobs.filtered(lambda j: j.method_name == "action_exchange_send")
        self.assertEqual(send.state, "wait_dependencies")
        # The runner commits generation before releasing its dependent send.
        generator = Job.load(self.env, (jobs - send).uuid)
        self.record._set_file_content("new checksum")
        self.record.edi_exchange_state = "output_pending"
        generator.set_done()
        generator.store()
        self.backend._check_output_exchange_sync(record_ids=self.record.ids)
        self.assertEqual(self._output_jobs(self.record), jobs)

    def test_sync_started_send(self):
        self.record._set_file_content("generated")
        self.record.edi_exchange_state = "output_pending"
        job = self.record.action_exchange_send()
        job.set_started()
        job.store()
        self.backend._check_output_exchange_sync(record_ids=self.record.ids)
        self.assertEqual(self._output_jobs(self.record), job.db_record())

    def test_sync_does_not_block_other_records_or_cancelled_jobs(self):
        job = self.record.action_exchange_generate()
        other = self.backend.create_record(
            "test_csv_output",
            {"model": self.partner._name, "res_id": self.partner.id},
        )
        self.backend._check_output_exchange_sync(
            record_ids=(self.record | other).ids, skip_send=True
        )
        self.assertEqual(self._output_jobs(self.record), job.db_record())
        self.assertEqual(len(self._output_jobs(other)), 1)
        job.set_cancelled()
        job.store()
        self.backend._check_output_exchange_sync(record_ids=self.record.ids)
        self.assertCountEqual(
            self._output_jobs(self.record).mapped("state"),
            ["cancelled", "pending", "wait_dependencies"],
        )

    def test_sync_failed_generation_with_waiting_send(self):
        self.backend._cron_check_output_exchange_sync(record_ids=self.record.ids)
        jobs = self._output_jobs(self.record)
        send = jobs.filtered(lambda j: j.method_name == "action_exchange_send")
        generation = jobs - send
        job = Job.load(self.env, generation.uuid)
        job.set_failed(exc_name="UserError", exc_message="Generation failed")
        job.store()
        self.assertEqual(send.state, "wait_dependencies")

        # A separate regeneration can replace the file while the old chain
        # can still be retried. Never bypass that chain with a second send.
        self.record._set_file_content("regenerated")
        self.record.edi_exchange_state = "output_pending"
        self.backend._cron_check_output_exchange_sync(record_ids=self.record.ids)
        self.assertEqual(self._output_jobs(self.record), jobs)
        generation.button_cancelled()
        self.assertEqual(send.state, "cancelled")
        self.backend._cron_check_output_exchange_sync(record_ids=self.record.ids)
        replacement = self._output_jobs(self.record) - jobs
        self.assertEqual(len(replacement), 1)
        self.assertEqual(replacement.method_name, "action_exchange_send")
        self.assertEqual(replacement.state, "pending")

    def test_sync_keeps_status_checks(self):
        self.record._set_file_content("generated")
        self.record.edi_exchange_state = "output_pending"
        self.record.action_exchange_send()
        self.record.edi_exchange_state = "output_sent"
        with patch.object(type(self.backend), "_exchange_output_check_state") as check:
            self.backend._cron_check_output_exchange_sync(
                record_ids=self.record.ids, skip_sent=False
            )
            check.assert_called_once_with(self.record)

    def test_sync_cron_multiple_backends(self):
        backends = self.backend | self.backend.copy({"name": "Second backend"})
        job = self.record.action_exchange_generate()
        job.set_started()
        job.store()
        # Count queue lookups, independently of registry and prefetch queries.
        job_model = type(self.env["queue.job"])
        with patch.object(
            job_model, "search_fetch", autospec=True, side_effect=job_model.search_fetch
        ) as fetch:
            backends._cron_check_output_exchange_sync(record_ids=self.record.ids)
            self.assertEqual(fetch.call_count, 1)
        self.assertEqual(self._output_jobs(self.record), job.db_record())
        # A later run in the same transaction must take a fresh snapshot.
        job.set_done()
        job.store()
        self.record._set_file_content("generated")
        self.record.edi_exchange_state = "output_pending"
        backends._cron_check_output_exchange_sync(record_ids=self.record.ids)
        self.assertEqual(len(self._output_jobs(self.record)), 2)
