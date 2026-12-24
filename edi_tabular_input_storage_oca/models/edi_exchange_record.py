# Copyright 2026 Quartile (https://www.quartile.co)
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

import logging
from functools import partial

from odoo import models

from odoo.addons.edi_storage_oca import utils

_logger = logging.getLogger(__name__)


class EDIExchangeRecord(models.Model):
    _inherit = "edi.exchange.record"

    def _on_split_concluded(self):
        """File the documents in error, for the sender to resend."""
        res = super()._on_split_concluded()
        backend = self.backend_id
        if not self.storage_id or not backend.input_dir_error:
            return res
        later = backend._find_existing_exchange_records(
            self.type_id,
            extra_domain=[
                ("exchange_filename", "=", self.exchange_filename),
                ("id", ">", self.id),
            ],
            count_only=True,
        )
        if later:
            # Resent since: what is filed under this name is the newer one's.
            return res
        path = self.type_id._storage_fullpath(
            backend.input_dir_error, self.exchange_filename
        ).as_posix()
        rows = self._split_error_rows()
        if rows:
            handler = self.env[self.type_id.process_model_id.model]
            content = handler._write_rows(self, rows)
            publish = partial(
                utils.add_file, self.storage_id, path, content, binary=True
            )
        else:
            # Written before its documents were retried with success.
            publish = partial(self._storage_remove, self.storage_id, path)
        # Not before the conclusion is committed: it may fail and run again.
        self.env.cr.postcommit.add(partial(self._storage_publish, publish))
        return res

    def _storage_publish(self, publish):
        """Run ``publish``; if the storage fails, leave the file to conclude again."""
        try:
            publish()
        except Exception:
            _logger.exception(
                "Rejected rows of exchange %s not filed, to be tried again", self.id
            )
            with self.env.registry.cursor() as cr:
                self.with_env(self.env(cr=cr)).split_concluded = False

    @staticmethod
    def _storage_remove(storage, path):
        if storage.fs.exists(path):
            storage.fs.rm(path)
