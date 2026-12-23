This module is a base to plug the transfers (stock pickings) into the EDI
framework.

It adds the EDI configurations of the transfers to the partners (*EDI > Transfers*
tab of the partner form). A configuration runs its snippet when one of these
triggers fires for a transfer of the partner:

- *On Transfer state change*: after the transfer is confirmed, done or
  cancelled (the state of a transfer is computed, so the module hooks the
  actions);
- the generic triggers of the EDI framework, when a transfer is created or
  written.

No component is needed: the configurations are plain data of the
`edi_core_oca` framework. To handle a transfer in your own way, add an EDI
configuration, or override the methods of the transfer in your module.
