On an output exchange type, tick *Send only once*. When an exchange of this
type is sent (state *Sent*, *Sent and processed* or *Sent and error*), the
sending of another exchange for the same record is refused with an error on
the exchange. The model of the record must inherit
`edi.send.once.consumer.mixin`, which gives the *Exported on* field and the
rule: a record not inheriting it is never refused. There are two ways to know that a record was already exported:

- By default, *any* outgoing exchange counts, using the *Exported on* field.
  It is set to the date of the last export when an exchange of a type sent
  only once is sent, and a record having it is refused. It means that the
  record has been exported at least once, by any exchange type; if the record
  is exported only once, it is also the first export.
- With *Check this exchange type only*, only the exchanges of the same
  exchange type count: the record is refused if another exchange of this type
  was sent for it. It relies on the exchange records: if they are deleted (vacuum), the record can be exported again. In
  this case, use the default.

To export again a record already exported, the users of the group *EDI Force
send once* (implied by *EDI Manager*) reset its *Exported on* date with
`action_edi_send_once_reset()`: nothing is sent, the record can be changed first,
and the reset is logged in its chatter.

Developers:

- the states meaning that an exchange was sent are listed in
  `_edi_send_once_sent_states` on `edi.exchange.record`;
- the decision is taken by `_edi_send_once_already_sent()` of the mixin:
  override it to change what "already exported" means;
- the date is set by `_edi_send_once_exchange_sent()` of the mixin.
