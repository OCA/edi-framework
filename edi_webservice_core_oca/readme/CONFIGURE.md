Go to "EDI -\> Config -\> Backends" and edit or create one. Find the tab
"Webservice" and add a webservice. On the webservice record you can
specify all the general parameters to connect to the service (see
`webservice_core` README for more details).

On the exchange type you want to send through a webservice, go to the
"Execution handlers" tab and set "Sender" to "EDI WebService Send
Handler".

By default the call uses the backend's own configuration (URL, auth,
...). If you want to take full control on if/how the webservice is used
you can do it via the exchange type's advanced settings.

Hence, assuming your webservice has a URL configured as
\`<https://my.endpoint/%7Bpath%7D>\`:

    execution_model:
      send:
        webservice:
          method: post  # mandatory
          kwargs:
            url_params:
              path: endpoint1/foo

For each call related to this type, you'll get a POST request against
https://my.endpoint/endpoint/foo.

`url_params` can contain all the keys needed for URL interpolation.

In addition, you can use `url` to override the full url used for the
call per exchange type.

If you want to send data as bytes you can use the option send_as_bytes
like:

    [...]
          webservice:
            send_as_bytes: true
    [...]

The *EDI User* group implies the *Webservice User* group (see
`webservice_core` README), so EDI users and queue jobs can send files
through a webservice without having access to the webservice credentials.
Other users sending exchanges need to be given the *Webservice User* group.
