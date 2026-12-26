Receives a CSV or Excel file and processes each of its documents as an
exchange of its own.

A file often carries many documents, such as the lines of several deliveries.
The file is split into one child exchange per document, holding its rows.
Each is processed on its own: a document in error keeps none of its changes
and does not stop the others, and it can be retried alone. With
`edi_queue_oca` installed, each document is a job.

The file tells what became of its documents: in progress, all processed, some
in error or all in error.
