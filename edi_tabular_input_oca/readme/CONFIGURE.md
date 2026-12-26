On an input exchange type, in the tab *Tabular Input*:

- *Document Column*: the column whose value tells which rows make one
  document. Empty, every row is a document.
- *Columns*: the columns of the file, with a type each. A value that is not
  of the type puts the document in error. Without columns, every column is
  text under the name its header gives.
- *Header Row*: whether the first row that is not empty holds the column
  names. The columns are read by position when it is unticked, and when no
  column is given a header: the header row is then only left out.

A file whose name ends in `.xlsx` is read as Excel, any other as CSV in the
encoding of the exchange type.

The process handler of the type is a model that inherits
`edi.oca.handler.tabular` and implements `_process_document`.
