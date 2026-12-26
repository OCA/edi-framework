# Copyright 2026 Quartile (https://www.quartile.co)
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

import os
from functools import partial

from odoo import models

from odoo.addons.edi_core_oca.utils import get_checksum
from odoo.addons.edi_storage_oca import utils


class EDIBackend(models.Model):
    _inherit = "edi.backend"

    def _storage_tabular_resent(self, exchange_type, remote_file_name):
        """Return whether a file is a new copy under a name already received.

        A sender resends a file to correct documents of it. The content tells:
        a file not moved out of the pending directory is found again as it was.
        """
        earlier = self._find_existing_exchange_records(
            exchange_type,
            extra_domain=[
                ("exchange_filename", "=", os.path.basename(remote_file_name))
            ],
        )
        # One still to receive takes in the file as it is now.
        if not earlier or earlier.filtered(lambda r: not r.exchange_file):
            return False
        # Both are of the content in base64, as the checksum of a record is.
        checksum = get_checksum(utils.get_file(self.storage_id, remote_file_name))
        return checksum not in earlier.mapped("exchange_filechecksum")

    def _storage_is_tabular(self, exchange_type):
        handler = self.env.get(exchange_type.process_model_id.model)
        return isinstance(handler, self.pool["edi.oca.handler.tabular"])

    @staticmethod
    def _storage_tabular_move(storage, sources, destination, checksum):
        """Move the file received, not one put in its place meanwhile."""
        fs = storage.fs
        for source in sources:
            if fs.exists(source) and get_checksum(utils.get_file(storage, source)) == (
                checksum
            ):
                fs.move(source, destination)
                break

    def _storage_tabular_file(self, exchange_record, directory):
        """Move the pending file of a tabular exchange, once committed.

        Return whether the exchange is one, and so its file dealt with here.
        """
        exc_type = exchange_record.type_id
        storage = exchange_record.storage_id
        if not storage or not directory or not self._storage_is_tabular(exc_type):
            return False
        name = exchange_record.exchange_filename
        # A file that could not be split is in the error directory when its
        # retry succeeds.
        sources = [self.input_dir_pending]
        if directory != self.input_dir_error and self.input_dir_error:
            sources.append(self.input_dir_error)
        self.env.cr.postcommit.add(
            partial(
                self._storage_tabular_move,
                storage,
                [
                    exc_type._storage_fullpath(source, name).as_posix()
                    for source in sources
                ],
                exc_type._storage_fullpath(directory, name).as_posix(),
                exchange_record.exchange_filechecksum,
            )
        )
        return True

    def _storage_on_edi_exchange_done(self, exchange_record):
        return self._storage_tabular_file(
            exchange_record, self.input_dir_done
        ) or super()._storage_on_edi_exchange_done(exchange_record)

    def _storage_on_edi_exchange_error(self, exchange_record):
        return self._storage_tabular_file(
            exchange_record, self.input_dir_error
        ) or super()._storage_on_edi_exchange_error(exchange_record)

    def _storage_create_record_if_missing(self, exchange_type, remote_file_name):
        if self._storage_is_tabular(exchange_type) and self._storage_tabular_resent(
            exchange_type, remote_file_name
        ):
            return self.create_record(
                exchange_type.code,
                self._storage_new_exchange_record_vals(
                    os.path.basename(remote_file_name)
                ),
            ).identifier
        return super()._storage_create_record_if_missing(
            exchange_type, remote_file_name
        )
