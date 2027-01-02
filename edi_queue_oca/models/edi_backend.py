# Copyright 2020 ACSONE SA
# Copyright 2021 Camptocamp
# Copyright 2025 Dixmit
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).


from odoo import models
from odoo.osv import expression

from odoo.addons.queue_job.exception import RetryableJobError
from odoo.addons.queue_job.job import ENQUEUED, PENDING, STARTED, WAIT_DEPENDENCIES


class EDIBackend(models.Model):
    _inherit = "edi.backend"

    def _cron_check_output_exchange_sync(self, **kw):
        if not self:
            return
        # The cron visits each backend once. Share the lookup only for this
        # pass, never across cron runs or transactions.
        backends = self.with_context(
            edi__active_output_ids=self._search_active_output_job_record_ids()
        )
        return super(EDIBackend, backends)._cron_check_output_exchange_sync(**kw)

    def _search_active_output_job_record_ids(self):
        # A standalone generation does not deduplicate a whole generate/send
        # graph. Also, the send identity can change when generation sets the
        # checksum. Match the actual targets, including jobs already running.
        jobs = (
            self.env["queue.job"]
            .sudo()
            .search_fetch(
                [
                    ("model_name", "=", "edi.exchange.record"),
                    (
                        "method_name",
                        "in",
                        ("action_exchange_generate", "action_exchange_send"),
                    ),
                    ("state", "in", (WAIT_DEPENDENCIES, PENDING, ENQUEUED, STARTED)),
                ],
                ["records"],
            )
        )
        return frozenset(record_id for job in jobs for record_id in job.records.ids)

    def _active_output_job_record_ids(self):
        busy = self.env.context.get("edi__active_output_ids")
        if isinstance(busy, frozenset):
            return busy
        return self._search_active_output_job_record_ids()

    def _get_new_output_exchange_records(self, record_ids=None):
        records = super()._get_new_output_exchange_records(record_ids=record_ids)
        if not records:
            return records
        busy = self._active_output_job_record_ids()
        return records.filtered(lambda rec: rec.id not in busy)

    def _output_pending_records_domain(self, skip_sent=True, record_ids=None):
        domain = super()._output_pending_records_domain(
            skip_sent=skip_sent, record_ids=record_ids
        )
        busy = self._active_output_job_record_ids()
        if record_ids:
            busy = busy.intersection(record_ids)
        if not busy:
            return domain
        # Keep status checks for sent records, only defer pending sends.
        return expression.AND(
            [
                domain,
                [
                    "|",
                    ("edi_exchange_state", "!=", "output_pending"),
                    ("id", "not in", list(busy)),
                ],
            ]
        )

    def _send_retryable_exceptions(self):
        # IOError is a base class for all connection errors
        # OSError is a base class for all errors
        # when dealing w/ internal or external systems or filesystems
        return (IOError, OSError)

    def _retryable_exception(self):
        return RetryableJobError
