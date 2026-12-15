With all the types that have been enabled "Deduplicate on Exchange" option, this module will check, when a record is created, if older records for the same record (or for the same type, when no record is linked) are still pending. If so, mark them as obsolete (except "block_obsolescence" records). An obsolete record is neither sent nor processed: its job does nothing.  
- "block_obsolescence" is an technical option on records to avoid
  marking them as obsolete.
- You can restrict deduplication to specific exchange states with the technical field "deduplicate_on_exchange_record_status" (comma-separated values from "edi_exchange_state").

With all the types that have been enabled "Delete obsolete records" option, the daily database cleanup (autovacuum) removes their obsolete records.
- Only records cancelled by the deduplication mechanism are deleted.
  Records cancelled manually or by other modules (e.g. to keep file
  versions) are never deleted.
- Existing cancelled records of types with "Deduplicate on Exchange"
  enabled have been flagged as deduplicated on upgrade, as the origin of
  their cancellation is unknown: manually cancelled ones are included.
