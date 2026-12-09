# Copyright 2021 Camptocamp SA
# @author: Simone Orsi <simone.orsi@camptocamp.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

from odoo import Command, exceptions

from .common import EDIEndpointCommonTestCase


class TestEndpoint(EDIEndpointCommonTestCase):
    def test_endpoint_find(self):
        self.assertEqual(
            self.env["edi.endpoint"]._find_endpoint("/edi/demo/try"), self.endpoint
        )

    def test_exchange_record(self):
        rec = self.endpoint.create_exchange_record()
        self.assertEqual(rec.edi_endpoint_id, self.endpoint)

    def test_route(self):
        rec = self.endpoint.copy(
            {
                "route": "/noprefix",
            }
        )
        self.assertEqual(rec.route, "/edi/noprefix")

    def test_endpoint_count(self):
        backend = self.endpoint.backend_id
        initial = backend.endpoints_count
        rec = self.endpoint.copy(
            {
                "route": "/another",
            }
        )
        self.assertEqual(backend.endpoints_count, initial + 1)
        rec.active = False
        self.assertEqual(backend.endpoints_count, initial)

    def test_archive_check(self):
        backend = self.endpoint.backend_id
        msg = r"The following backend\(s\) have endpoints attached*"
        with self.assertRaisesRegex(exceptions.UserError, msg):
            backend.active = False
        backend.endpoint_ids.active = False
        backend.active = False

    def test_sync(self):
        # FIXME: just testing if the method here is available on GH
        self.endpoint._handle_registry_sync()

    def test_create_exchange_record_with_file_content(self):
        content = "This is a test"
        rec = self.endpoint.create_exchange_record(file_content=content)
        self.assertEqual(rec.exchange_file.content.decode("utf-8"), content)

    def test_access_and_multi_company(self):
        company2 = self.env["res.company"].create({"name": "EDI company 2"})
        manager = self.env["res.users"].create(
            {
                "name": "EDI manager",
                "login": "edi_endpoint_manager",
                "group_ids": [
                    Command.set([self.env.ref("base_edi.group_edi_manager").id])
                ],
                "company_ids": [Command.set([company2.id])],
                "company_id": company2.id,
            }
        )
        user = self.env["res.users"].create(
            {
                "name": "EDI user",
                "login": "edi_endpoint_user",
                "group_ids": [Command.set([self.env.ref("base.group_user").id])],
            }
        )
        other_company = self.endpoint.copy(
            {"route": "/other", "company_id": self.env.company.id}
        )
        shared = self.endpoint.copy({"route": "/shared", "company_id": False})
        endpoints = other_company | shared
        with self.subTest(case="manager only sees own company and shared"):
            visible = endpoints.with_user(manager)._filtered_access("read")
            self.assertEqual(visible, shared)
        with (
            self.subTest(case="plain internal user has no access"),
            self.assertRaises(exceptions.AccessError),
        ):
            shared.with_user(user).check_access("read")
