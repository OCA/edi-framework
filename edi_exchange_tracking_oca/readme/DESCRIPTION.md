Keeps a light trace of the exchanges of each record, without keeping the
exchange records themselves, and optionally the payload last exported.

For the output exchange types that ask for it, a row is stored for each
record and exchange type when an exchange happens: its creation date is the
date of the first exchange, its write date the date of the last one. The
exchange records can be deleted (vacuum), the trace stays.
