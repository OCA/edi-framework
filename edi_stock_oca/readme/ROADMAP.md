- The EDI configuration of a picking is taken from its partner
  (`edi_stock_picking_conf_ids`). Only incoming and outgoing transfers have a
  partner: internal transfers never get a configuration. A configuration
  taken from the warehouse (or the operation type) should cover them.
  For the exchanges with a WMS this is not needed: the exchange type is set on
  the operation type (`edi_wms_exchange_type_id`, from `edi_wms_stock_output_oca`
  in OCA/edi-framework-wms), as the recipient is always the same system, unlike
  the customers or suppliers of the partner based configurations.
- Scrap is not covered.
- `on_edi_stock_picking_state_change` runs on every call of `action_confirm`,
  `_action_done` and `action_cancel`, even if the state does not change (e.g.
  `action_confirm` called again on an assigned transfer when the quantity of
  a sale order line is increased, or cancelling a transfer without moves, as
  core writes the state directly). The configurations must be idempotent
  until a guard is added.
