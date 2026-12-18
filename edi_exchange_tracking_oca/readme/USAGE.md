On the exchange type, tick *Track exchanges*: when an exchange of this type
happens (output: state *Sent*, *Sent and processed* or *Sent and error*;
input: *Received*) the trace of its record is created or updated. The traces
are listed in *EDI > Exchanges > Tracking*.

To keep also the payload last exported, tick *Track the exported payload*
(output only, it implies *Track exchanges*).

Developers: inherit `edi.exchange.tracking.consumer.mixin` on the model whose
records are exchanged. It gives the records:

- `edi_tracking_ids`: their traces, usable in domains, e.g.
  `[("edi_tracking_ids", "=", False)]` for the records never exchanged;
- `edi_tracking_get(exchange_type)`: the trace of the record for an exchange
  type;
- `edi_payload_get_output(exchange_type)` returns the payload stored for the
  record, or an empty dict if nothing was exported yet;
- `edi_payload_set_output(payload, exchange_type)` replaces the stored payload
  in the handler, after each successful send;
- `_edi_payload_has_changes(payload, exchange_type)` tells whether `payload`
  holds anything not exported yet: true when nothing was exported, or when a
  key holds a value different from the stored one. Override it to refine the
  comparison for a model.

The states tracked are listed in `_edi_tracking_states` of
`edi.exchange.record`.

When two transactions track the same record and type for the first time
concurrently, the second one fails on the unique constraint. With `edi_queue_oca`,
`edi_exchange_tracking_queue_oca` is installed automatically and turns this
into a retry of the job.
