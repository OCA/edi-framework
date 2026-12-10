# Copyright 2026 Camptocamp SA
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from urllib.parse import urlparse

import responses
from requests import PreparedRequest, Session

from odoo import exceptions
from odoo.tests.common import new_test_user

from ..hooks import uninstall_hook
from .common import TestEDIWebserviceCoreBase


class TestSend(TestEDIWebserviceCoreBase):
    @classmethod
    def setUpClass(cls):
        cls._super_send = Session.send
        super().setUpClass()

    @classmethod
    def _setup_records(cls):  # pylint:disable=missing-return
        super()._setup_records()
        cls.settings = """
        execution_model:
          send:
            webservice:
              method: post
              kwargs:
                url_params:
                  endpoint: push/here
        """
        cls.record.type_id.set_settings(cls.settings)

    @classmethod
    def _request_handler(cls, s: Session, r: PreparedRequest, /, **kw):
        # Allow request to test custom URL
        if urlparse(r.url).netloc == "foo.test":
            return cls._super_send(s, r)
        return super()._request_handler(s, r, **kw)

    def _get_handler(self):
        return self.env["edi.webservice.send"]

    def test_call_params(self):
        """Call params are read from the exchange type settings."""
        handler = self._get_handler()
        ws_settings = handler._get_ws_settings(self.record)
        method, pargs, kwargs = handler._get_call_params(self.record, ws_settings)
        self.assertEqual(method, "post")
        self.assertEqual(pargs, [])
        self.assertEqual(kwargs["data"], "This is a simple file")
        self.assertEqual(kwargs["url_params"], {"endpoint": "push/here"})

    def test_no_method(self):
        """A missing `method` in the settings raises a user error."""
        handler = self._get_handler()
        msg = "`method` is required in `webservice` type settings"
        with self.assertRaisesRegex(exceptions.UserError, msg):
            handler._get_call_params(self.record, {})

    @responses.activate
    def test_send(self):
        """Send posts the exchange file content to the webservice URL."""
        url = "https://foo.test/push/here"
        responses.add(responses.POST, url, body="{}")
        result = self._get_handler().send(self.record)
        self.assertEqual(result, b"{}")
        self.assertEqual(
            responses.calls[0].request.headers["Content-Type"], "application/xml"
        )
        self.assertEqual(responses.calls[0].request.body, "This is a simple file")

    def test_send_as_bytes(self):
        """`send_as_bytes` makes the handler pass the data as bytes."""
        settings = """
        execution_model:
          send:
            webservice:
              method: post
              send_as_bytes: true
              kwargs:
                url_params:
                  endpoint: push/here
        """
        self.record.type_id.set_settings(settings)
        handler = self._get_handler()
        ws_settings = handler._get_ws_settings(self.record)
        method, pargs, kwargs = handler._get_call_params(self.record, ws_settings)
        self.assertEqual(kwargs["data"], b"This is a simple file")

    @responses.activate
    def test_exchange_send_dispatch(self):
        """The regular EDI send dispatch reaches the webservice handler."""
        # `send_model_id` on the exchange type is enough for the regular
        # EDI framework dispatch (`backend.exchange_send`) to reach our
        # handler - not just direct calls to it.
        self.record.type_id.send_model_id = self.env.ref(
            "edi_webservice_core_oca.model_edi_webservice_send"
        )
        self.record.edi_exchange_state = "output_pending"
        url = "https://foo.test/push/here"
        responses.add(responses.POST, url, body="{}")
        self.backend.exchange_send(self.record)
        self.assertEqual(len(responses.calls), 1)
        self.assertEqual(responses.calls[0].request.body, "This is a simple file")

    @responses.activate
    def test_send_as_edi_user(self):
        """An EDI user can send without access to the webservice credentials."""
        user = new_test_user(
            self.env,
            login="edi_ws_sender",
            groups="base.group_user,base_edi.group_edi_user",
        )
        url = "https://foo.test/push/here"
        responses.add(responses.POST, url, body="{}")
        result = self._get_handler().with_user(user).send(self.record.with_user(user))
        self.assertEqual(result, b"{}")

    def test_send_without_webservice_user_group(self):
        """An internal user without the Webservice User group cannot send."""
        user = new_test_user(self.env, login="no_ws_sender", groups="base.group_user")
        with self.assertRaisesRegex(exceptions.AccessError, "webservice"):
            self._get_handler().with_user(user).send(self.record.with_user(user))

    def test_edi_user_implies_webservice_user(self):
        """The EDI User group gives the Webservice User group."""
        group = self.env.ref("base_edi.group_edi_user")
        ws_group = self.env.ref("webservice_core.group_webservice_user")
        self.assertIn(ws_group, group.all_implied_ids)

    def test_uninstall_hook(self):
        """Uninstalling the module removes the Webservice User group of EDI users."""
        group = self.env.ref("base_edi.group_edi_user")
        ws_group = self.env.ref("webservice_core.group_webservice_user")
        user = new_test_user(
            self.env, login="edi_user", groups="base_edi.group_edi_user"
        )
        self.assertIn(ws_group, user.all_group_ids)
        uninstall_hook(self.env)
        self.assertNotIn(ws_group, group.all_implied_ids)
        self.assertNotIn(ws_group, user.all_group_ids)
