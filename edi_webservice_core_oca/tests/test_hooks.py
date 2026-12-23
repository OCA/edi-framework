# Copyright 2026 Camptocamp SA
# @author Simone Orsi <simahawk@gmail.com>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
import yaml

from odoo.tests import tagged

from ..hooks import (
    migrate_component_based_exchange_types,
    migrate_exchange_type,
    migrate_execution_url_params,
)
from .common import TestEDIWebserviceCoreBase

HOOKS_LOGGER = "odoo.addons.edi_webservice_core_oca.hooks"

OLD_SETTINGS = """
components:
  send:
    work_ctx:
      webservice:
        method: post
        send_as_bytes: true
        kwargs:
          url_params:
            endpoint: push/old
            other: value
"""


@tagged("post_install", "-at_install")
class TestMigrationHelpers(TestEDIWebserviceCoreBase):
    @classmethod
    def _setup_records(cls):  # pylint:disable=missing-return
        super()._setup_records()
        cls.etype = cls.record.type_id
        cls.etype.webservice_endpoint_id = False
        cls.etype.advanced_settings_edit = OLD_SETTINGS

    def _settings(self):
        return yaml.safe_load(self.etype.advanced_settings_edit)

    def _assert_other_param_warning(self, logs, endpoint):
        """Assert the only warning is the one for the `other` url_param."""
        self.assertEqual(
            logs.output,
            [
                (
                    f"WARNING:{HOOKS_LOGGER}:webservice.endpoint({endpoint.id}): "
                    "url_param 'other' is not a placeholder in the backend URL, "
                    "kept in YAML for manual review."
                )
            ],
        )

    def test_migrate_exchange_type(self):
        """Old component settings are moved to an endpoint and new keys."""
        with self.assertLogs(HOOKS_LOGGER, "WARNING") as logs:
            moved = migrate_exchange_type(self.env, self.etype)
        endpoint = self.etype.webservice_endpoint_id
        self._assert_other_param_warning(logs, endpoint)
        self.assertEqual(moved, {"endpoint"})
        self.assertEqual(endpoint.http_method, "post")
        self.assertEqual(endpoint.path, "push/old")
        self.assertEqual(endpoint.tech_name, self.etype.code)
        self.assertTrue(self.etype.webservice_send_as_bytes)
        self.assertEqual(
            self._settings(),
            {
                "execution_model": {
                    "send": {
                        "webservice": {"kwargs": {"url_params": {"other": "value"}}}
                    }
                }
            },
        )

    def test_migrate_exchange_type_no_settings(self):
        """Types without explicit webservice settings are left alone."""
        self.etype.advanced_settings_edit = "components: {}"
        self.assertEqual(migrate_exchange_type(self.env, self.etype), set())
        self.assertFalse(self.etype.webservice_endpoint_id)

    def test_migrate_execution_url_params(self):
        """Already migrated types get `endpoint` url_param moved to the path."""
        self.etype.advanced_settings_edit = """
execution_model:
  send:
    webservice:
      method: put
      kwargs:
        url_params:
          endpoint: push/new
"""
        done = migrate_execution_url_params(self.env, self.etype)
        self.assertEqual(done, self.etype)
        endpoint = self.etype.webservice_endpoint_id
        self.assertEqual(endpoint.path, "push/new")
        self.assertEqual(endpoint.http_method, "put")
        self.assertNotIn(
            "kwargs", self._settings()["execution_model"]["send"]["webservice"]
        )

    def test_migrate_component_based_exchange_types(self):
        """A component-based type is switched to the webservice send handler."""
        component_model = self.env.ref(
            "edi_component_oca.model_edi_oca_component_handler",
            raise_if_not_found=False,
        )
        if not component_model:
            self.skipTest("edi_component_oca not installed")
        self.etype.send_model_id = component_model
        self.ws_backend.url = "https://foo.test/{endpoint}"
        with self.assertLogs(HOOKS_LOGGER, "WARNING") as logs:
            migrated = migrate_component_based_exchange_types(self.env, self.etype)
        self._assert_other_param_warning(logs, self.etype.webservice_endpoint_id)
        handler = self.env.ref("edi_webservice_core_oca.model_edi_webservice_send")
        self.assertEqual(migrated, self.etype)
        self.assertEqual(self.etype.send_model_id, handler)
        self.assertEqual(self.etype.webservice_endpoint_id.path, "push/old")
        # placeholder moved to the endpoint path is stripped from the URL
        self.assertEqual(self.ws_backend.url, "https://foo.test")
