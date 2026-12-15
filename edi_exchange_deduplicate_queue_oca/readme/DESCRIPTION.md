Glue module between `edi_exchange_deduplicate_oca` and `edi_queue_oca`.

When an exchange record is cancelled (e.g. superseded by a fresher one), its jobs that have not started yet
are cancelled, so that cancelled records are not generated, sent or processed.
