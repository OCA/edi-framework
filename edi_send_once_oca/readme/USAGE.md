On an output exchange type, tick *Send only once*. When an exchange of this
type is sent (state *Sent*, *Sent and processed* or *Sent and error*), it is
tracked (see `edi_exchange_tracking_oca`) and the sending of another exchange
for the same record is refused with an error on the exchange. The model of the
record must inherit `edi.send.once.consumer.mixin`, which gives the *Exported*
and *Exported on* fields and the rule: a record not inheriting it is never
refused. There are two ways to know that a record was already exported:

- By default, *any* exchange tracked counts: the record is refused if it has
  any tracking (`edi_exported`), whatever the exchange type. *Exported on* is
  the date of the last export; if the record is exported only once, it is also
  the first export.
- With *Check this exchange type only*, only the exchanges of the same
  exchange type count: the record is refused if an exchange of this type was
  sent for it.

The trackings stay when the exchange records are deleted (vacuum).

To export again a record already exported, the users of the group *EDI Force
send once* (implied by *EDI Manager*) reset it with
`action_edi_send_once_reset()`: it deletes the trackings of the record (and the
payloads they hold). Nothing is sent: the record can be changed first, and the
reset is logged in its chatter.

Developers:

- the states meaning that an exchange was sent are listed in
  `_edi_tracking_states` of `edi.exchange.record`;
- the decision is taken by `_edi_send_once_already_sent()` of the mixin:
  override it to change what "already exported" means;
- `edi_exported` is searchable: `[("edi_exported", "=", False)]`.
