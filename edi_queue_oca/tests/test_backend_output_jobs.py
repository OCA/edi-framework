# Copyright 2020 ACSONE
# Copyright 2021 Camptocamp
# @author: Simone Orsi <simahawk@gmail.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).


from odoo_test_helper import FakeModelLoader

from odoo.tests import tagged

from odoo.addons.edi_core_oca.tests.common import EDIBackendCommonTestCase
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

    def setUp(self):
        super().setUp()
        # The fake handler model is not registered by the common test case in 18.0
        self.loader = FakeModelLoader(self.env, self.__module__)
        self.loader.backup_registry()
        self.addCleanup(self.loader.restore_registry)
        from odoo.addons.edi_core_oca.tests.fake_models import EdiTestExecution

        self.loader.update_registry((EdiTestExecution,))
        model = self.env["ir.model"]._get("edi.framework.test.execution")
        self.record.type_id.generate_model_id = model
        self.record.type_id.send_model_id = model
        self.record.type_id.output_validate_model_id = model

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

    def test_generate_send_chained(self):
        """Generating and sending a record queues one chain of two jobs.

        Scenario:
            1. Ask a new output record to be generated and sent.
            2. Run the queued jobs.
        Expected:
            - A generate job and a send job are queued.
            - The send job waits for the generate job and gets the top priority.
            - Once both ran, the record has been sent.
        """
        with trap_jobs() as trap:
            self.record.action_exchange_generate_send_chained()
            trap.assert_jobs_count(2)
            trap.assert_enqueued_job(self.record.action_exchange_generate)
            trap.assert_enqueued_job(
                self.record.action_exchange_send, properties={"priority": 0}
            )
            generate_job, send_job = sorted(
                trap.enqueued_jobs, key=lambda job: job.method_name
            )
            self.assertEqual(send_job.depends_on, {generate_job})
            trap.perform_enqueued_jobs()
        self.assertRecordValues(self.record, [{"edi_exchange_state": "output_sent"}])
