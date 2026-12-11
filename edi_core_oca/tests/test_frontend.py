# Copyright 2025 Dixmit
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
import odoo

from odoo.addons.web.tests.test_js import WebSuite


@odoo.tests.tagged("post_install", "-at_install")
class TestEdiCoreOCAFrontend(WebSuite):
    """Test EDI Core OCA Frontend"""

    def _get_hoot_filters(self, addons_from_asset_bundle, available_modules):
        return super()._get_hoot_filters(addons_from_asset_bundle, ["edi_core_oca"])

    def test_edi_core_oca(self, modules):
        self.test_unit_desktop(modules)
