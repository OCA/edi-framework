The exchange records are meant to be cleaned up after a while, but some
features need to know that an exchange happened long ago: that a record was
already sent (see `edi_send_once_oca`), or what was sent, to send only what
changed since the last export. Each integration used to store this on its
own. This module stores it once, for any model.
