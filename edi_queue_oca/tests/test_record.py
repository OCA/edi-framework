# Copyright 2020 ACSONE
# Copyright 2022 Camptocamp SA
# @author: Simone Orsi <simahawk@gmail.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

from datetime import datetime

from freezegun import freeze_time

from odoo.addons.queue_job.delay import DelayableRecordset

from .common import EDIQueueCommonTestCase


class EDIRecordTestCase(EDIQueueCommonTestCase):
    def test_with_delay_override(self):
        record = self._make_record()
        parent_channel = self.env["queue.job.channel"].create(
            {
                "name": "parent_test_chan",
                "parent_id": self.env.ref("queue_job.channel_root").id,
            }
        )
        channel = self.env["queue.job.channel"].create(
            {"name": "test_chan", "parent_id": parent_channel.id}
        )
        self.exchange_type_in.job_channel_id = channel
        self.exchange_type_in.job_priority = 5
        # re-enable job delayed feature
        delayed = self._get_delayed(record)
        self.assertTrue(isinstance(delayed, DelayableRecordset))
        self.assertEqual(delayed.recordset, record)
        self.assertEqual(delayed.delayable.channel, "root.parent_test_chan.test_chan")
        self.assertEqual(delayed.delayable.priority, 5)

    @freeze_time("2024-01-15 20:00:00")
    def test_with_delay_job_eta_applied(self):
        """The ETA of the exchange type is applied to the job, on the same day."""
        record = self._make_record()
        parent_channel = self.env["queue.job.channel"].create(
            {
                "name": "parent_test_chan",
                "parent_id": self.env.ref("queue_job.channel_root").id,
            }
        )
        channel = self.env["queue.job.channel"].create(
            {"name": "test_chan", "parent_id": parent_channel.id}
        )
        self.exchange_type_in.job_channel_id = channel
        self.exchange_type_in.job_priority = 5
        self.exchange_type_in.job_eta_enabled = True
        self.exchange_type_in.job_eta_tz = "UTC"
        self.exchange_type_in.job_eta_hour = "22"
        self.exchange_type_in.job_eta_minute = "00"
        delayed = self._get_delayed(record)
        job_eta = delayed.delayable.eta
        expected_eta = datetime(2024, 1, 15, 22, 0)
        self.assertTrue(isinstance(delayed, DelayableRecordset))
        self.assertEqual(delayed.recordset, record)
        self.assertEqual(job_eta, expected_eta)
        self.assertEqual(delayed.delayable.channel, "root.parent_test_chan.test_chan")
        self.assertEqual(delayed.delayable.priority, 5)
