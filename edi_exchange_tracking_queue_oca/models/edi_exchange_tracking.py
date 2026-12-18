# Copyright 2026 Camptocamp SA
# @author Ricardo Almeida Soares <ricardo.almeidasoares@camptocamp.com>
# @author Simone Orsi <simone.orsi@camptocamp.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

from odoo import api, models

from odoo.addons.queue_job.exception import RetryableJobError


class EdiExchangeTracking(models.Model):
    _inherit = "edi.exchange.tracking"

    @api.model
    def _edi_tracking_concurrent_create_error(self, record, exchange_type, error):
        # OVERRIDE: retry the job, next time it finds the tracking created by
        # the concurrent job (and merges its own payload on top of it).
        return RetryableJobError(
            f"The tracking of {record} for {exchange_type.display_name} was "
            "created by a concurrent job."
        )
