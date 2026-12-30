Check the "Form button" rule again when the user clicks its button.

Until now a rule only decided if the button was visible. If the record changed
after the form was loaded, a click still created the exchange. An error is now
raised instead. Python calls to `edi_create_exchange_record` are not affected.
