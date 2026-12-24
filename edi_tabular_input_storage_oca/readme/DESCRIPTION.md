Completes `edi_tabular_input_oca` for files received through
`edi_storage_oca`.

- Once every document of a file is processed, in error or cancelled, the rows
  of those in error are written to the input error directory of the backend,
  under the name of the file and in its format, for the sender to correct and
  resend. Its rows are numbered anew: an error on the file resent names the
  row of that file, not of the first one. It is removed once a retry leaves
  none in error.
- A file found again under a name already received is taken in again when
  its content differs: the sender corrected it and resent it. The same
  content is not; retry its documents in error instead.
- A file is not moved to the done or error directory when another was put
  in its place meanwhile.
