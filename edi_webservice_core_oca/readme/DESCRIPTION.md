Attach a `webservice.backend` to an EDI backend, and send EDI exchange
files through it.

This module provides:

- The `webservice_backend_id` field on `edi.backend`.
- `edi.webservice.send`, a plain `send_model_id` handler that sends the
  exchange file through the backend's webservice - no `component`
  dependency.

`edi_webservice_component_oca` provides the `component`-based equivalent
(`components/send.py`) - a legacy integration style, kept in its own
module so installing it (and `component` with it) is opt-in.

In Odoo 20.0 the deprecated `edi_webservice_oca` umbrella is not provided
any more: depend on this module, and additionally on
`edi_webservice_component_oca` if you use the `component`-based
integration.
