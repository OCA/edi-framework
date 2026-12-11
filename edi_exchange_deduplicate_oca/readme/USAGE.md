With all the types that have been enabled "Deduplicate on Send" option, this module will check their records if a fresher one does not exist for the same record. If so, mark the oldest one as cancelled and flag it as "Deduplicated" (except "block_obsolescence" records)  
- "block_obsolescence" is an technical option on records to avoid
  marking them as obsolete.

With all the types that have been enabled "Delete obsolete records" option, the cron will remove their deduplicated records.  
- Only records cancelled by the deduplication mechanism are deleted.
  Records cancelled manually or by other modules (e.g. to keep file
  versions) are never deleted.
- Existing cancelled records of types with "Deduplicate on Send" enabled
  have been flagged as deduplicated on upgrade, as the origin of their
  cancellation is unknown: manually cancelled ones are included.
