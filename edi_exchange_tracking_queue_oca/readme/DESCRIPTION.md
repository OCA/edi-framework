Glue between `edi_exchange_tracking_oca` and `edi_queue_oca`, installed
automatically with both.

When a job tracks an exchange (or stores the payload) of a record whose
tracking was just created by a concurrent job, the job is retried instead of
failing.
