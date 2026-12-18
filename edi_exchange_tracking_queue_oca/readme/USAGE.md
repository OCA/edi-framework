Nothing to configure. Run the exports storing payloads, or tracking the
exchanges, as queue jobs (as `edi_queue_oca` does for exchange records): a job
failing on a concurrent creation is retried as any `RetryableJobError`.
