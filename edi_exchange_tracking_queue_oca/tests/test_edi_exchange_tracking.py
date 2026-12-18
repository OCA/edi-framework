# Copyright 2026 Camptocamp SA
# @author Ricardo Almeida Soares <ricardo.almeidasoares@camptocamp.com>
# @author Simone Orsi <simone.orsi@camptocamp.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

from unittest.mock import patch

from odoo.tests import tagged

from odoo.addons.edi_exchange_tracking_oca.tests.common import TrackingTestCase
from odoo.addons.queue_job.exception import RetryableJobError


@tagged("post_install", "-at_install")
class TestEdiExchangeTrackingQueue(TrackingTestCase):
    """Retry the job tracking an exchange created concurrently."""

    def test_tracking_created_concurrently_is_retried(self):
        """A tracking created by a concurrent job makes the job retry."""
        self.tracking_model._edi_tracking_upsert(
            self.record, self.exchange_type, payload={"name": "first"}
        )
        # A tracking committed by a concurrent job after this transaction
        # started is not visible to it: the lookup misses it and the insert
        # collides with it.
        with (
            patch.object(
                type(self.tracking_model),
                "_edi_tracking_find",
                return_value=self.tracking_model.browse(),
            ),
            self.assertRaises(RetryableJobError),
        ):
            self.tracking_model._edi_tracking_upsert(
                self.record, self.exchange_type, payload={"name": "second"}
            )
        self.assertEqual(
            self.record.edi_payload_get_output(self.exchange_type), {"name": "first"}
        )
