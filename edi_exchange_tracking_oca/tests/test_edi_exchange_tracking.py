# Copyright 2026 Camptocamp SA
# @author Simone Orsi <simahawk@gmail.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

from unittest import mock
from unittest.mock import patch

from psycopg2.errors import UniqueViolation

from odoo.exceptions import UserError
from odoo.tests import new_test_user, tagged

from .common import TrackingTestCase


@tagged("post_install", "-at_install")
class TestEdiExchangeTracking(TrackingTestCase):
    """Keep track of the exchanges of the records."""

    def test_payload_implies_tracking(self):
        """Tracking the payload tracks the exchanges."""
        exchange_type = self._create_type("output", track_payload=True)
        self.assertTrue(exchange_type.track_exchange)

    def test_default_is_not_tracked(self):
        """Tracking is opt-in on the exchange type."""
        exchange_type = self._create_type("output")
        self.assertFalse(exchange_type.track_exchange)
        self.assertFalse(exchange_type.track_payload)

    def test_sent_creates_the_tracking(self):
        """The first exchange sent creates the tracking of the record."""
        exchange_record = self._exchange()
        for state in ("output_sent", "output_sent_and_processed"):
            self._trackings().unlink()
            exchange_record.edi_exchange_state = state
            tracking = self._trackings()
            self.assertEqual(tracking.type_id, self.exchange_type, state)
            self.assertEqual(tracking.last_exchange_record_id, exchange_record, state)

    def test_not_sent_is_not_tracked(self):
        """An exchange not sent leaves no tracking."""
        exchange_record = self._exchange()
        exchange_record.edi_exchange_state = "output_error_on_send"
        self.assertFalse(self._trackings())

    def test_type_not_tracking_is_ignored(self):
        """An exchange of a type that does not track leaves no tracking."""
        exchange_type = self._create_type("output")
        self._exchange(exchange_type).edi_exchange_state = "output_sent"
        self.assertFalse(self._trackings())

    def test_next_exchange_updates_the_tracking(self):
        """The next exchange of the type updates the same tracking."""
        first, second = self._exchange(), self._exchange()
        first.edi_exchange_state = "output_sent"
        tracking = self._trackings()
        second.edi_exchange_state = "output_sent"
        self.assertEqual(self._trackings(), tracking)
        self.assertEqual(tracking.last_exchange_record_id, second)

    def test_one_tracking_per_type(self):
        """Each exchange type has its own tracking of the record."""
        other = self._create_type("output", track_exchange=True)
        self._exchange().edi_exchange_state = "output_sent"
        self._exchange(other).edi_exchange_state = "output_sent"
        self.assertEqual(self._trackings().type_id, self.exchange_type | other)

    def test_input_received_is_tracked(self):
        """The input exchanges are tracked when received."""
        exchange_type = self._create_type("input", track_exchange=True)
        self._exchange(exchange_type).edi_exchange_state = "input_received"
        self.assertEqual(self._trackings().type_id, exchange_type)

    def test_states_can_be_overridden(self):
        """The states meaning that an exchange happened are a class attribute."""
        exchange_record = self._exchange()
        with mock.patch.dict(
            type(exchange_record)._edi_tracking_states, {"output": ("output_pending",)}
        ):
            exchange_record.edi_exchange_state = "output_sent"
            self.assertFalse(self._trackings())
            exchange_record.edi_exchange_state = "output_pending"
            self.assertTrue(self._trackings())

    def test_tracking_survives_the_exchange_record(self):
        """The tracking stays when the exchange record is deleted."""
        exchange_record = self._exchange()
        exchange_record.edi_exchange_state = "output_sent"
        exchange_record.unlink()
        tracking = self._trackings()
        self.assertTrue(tracking)
        self.assertFalse(tracking.last_exchange_record_id)

    def test_tracking_ids_of_the_record(self):
        """The record sees its trackings, usable in domains."""
        self._exchange().edi_exchange_state = "output_sent"
        self.assertEqual(self.record.edi_tracking_ids, self._trackings())
        self.assertFalse(self.other_record.edi_tracking_ids)
        records = self.record | self.other_record
        self.assertEqual(
            records.search([("edi_tracking_ids", "!=", False)]) & records, self.record
        )
        self.assertEqual(
            records.search([("edi_tracking_ids", "=", False)]) & records,
            self.other_record,
        )

    def test_tracking_ids_seen_in_the_same_transaction(self):
        """The cached trackings of a record are refreshed when it is tracked."""
        self.assertFalse(self.record.edi_tracking_ids)
        self._exchange().edi_exchange_state = "output_sent"
        self.assertTrue(self.record.edi_tracking_ids)

    def test_unlink_record_deletes_the_trackings(self):
        """Deleting a record deletes its trackings."""
        self._exchange().edi_exchange_state = "output_sent"
        tracking = self._trackings()
        self.record.unlink()
        self.assertFalse(tracking.exists())

    def test_autovacuum_deletes_orphans(self):
        """The trackings of records that do not exist any more are deleted."""
        kept = self.tracking_model._edi_tracking_upsert(self.record, self.exchange_type)
        orphan = self.tracking_model.create(
            {
                "model": self.record._name,
                "res_id": self.other_record.id + 1000,
                "type_id": self.exchange_type.id,
            }
        )
        self.tracking_model._gc_edi_exchange_tracking()
        self.assertTrue(kept.exists())
        self.assertFalse(orphan.exists())

    def test_internal_user_reads_the_trackings(self):
        """An internal user sees the trackings of a record."""
        self._exchange().edi_exchange_state = "output_sent"
        user = new_test_user(self.env, login="edi_tracking_user")
        self.assertTrue(self.record.with_user(user).edi_tracking_ids)


@tagged("post_install", "-at_install")
class TestEdiExchangeTrackingPayload(TrackingTestCase):
    """Store and read the payload exported for a record."""

    def test_get_payload_nothing_stored(self):
        """A record never exported has an empty payload."""
        self.assertEqual(self.record.edi_payload_get_output(self.exchange_type), {})

    def test_set_payload_creates(self):
        """The first payload stored creates the tracking of the record."""
        stored = self.record.edi_payload_set_output(
            {"name": "first"}, self.exchange_type
        )
        self.assertEqual(stored.model, "edi.exchange.tracking.consumer.test")
        self.assertEqual(stored.res_id, self.record.id)
        self.assertEqual(
            self.record.edi_payload_get_output(self.exchange_type), {"name": "first"}
        )

    def test_set_payload_replaces(self):
        """A new payload replaces the stored one, on the same tracking."""
        first = self.record.edi_payload_set_output(
            {"name": "first", "a": 1}, self.exchange_type
        )
        second = self.record.edi_payload_set_output(
            {"name": "second"}, self.exchange_type
        )
        self.assertEqual(first, second)
        self.assertEqual(
            self.record.edi_payload_get_output(self.exchange_type), {"name": "second"}
        )

    def test_set_payload_empty(self):
        """Storing no payload stores an empty dict."""
        self.record.edi_payload_set_output(None, self.exchange_type)
        self.assertEqual(self.record.edi_payload_get_output(self.exchange_type), {})
        self.assertTrue(self.record.edi_tracking_get(self.exchange_type))

    def test_payload_per_record(self):
        """Each record has its own payload."""
        self.record.edi_payload_set_output({"name": "one"}, self.exchange_type)
        self.other_record.edi_payload_set_output({"name": "two"}, self.exchange_type)
        self.assertEqual(
            self.record.edi_payload_get_output(self.exchange_type), {"name": "one"}
        )
        self.assertEqual(
            self.other_record.edi_payload_get_output(self.exchange_type),
            {"name": "two"},
        )

    def test_payload_per_exchange_type(self):
        """Each exchange type has its own payload of the record."""
        other = self._create_type("output", track_payload=True)
        self.record.edi_payload_set_output({"name": "one"}, self.exchange_type)
        self.record.edi_payload_set_output({"name": "two"}, other)
        self.assertEqual(
            self.record.edi_payload_get_output(self.exchange_type), {"name": "one"}
        )
        self.assertEqual(self.record.edi_payload_get_output(other), {"name": "two"})

    def test_payload_refused_when_not_tracked(self):
        """The payload cannot be stored for a type that does not track it."""
        exchange_type = self._create_type("output", track_exchange=True)
        with self.assertRaisesRegex(
            UserError,
            f"The exchange type {exchange_type.display_name} does not track the "
            "exported payload.",
        ):
            self.record.edi_payload_set_output({"name": "x"}, exchange_type)

    def test_set_payload_created_concurrently(self):
        """A tracking created concurrently raises, the transaction stays usable."""
        self.record.edi_payload_set_output({"name": "first"}, self.exchange_type)
        # A tracking committed by a concurrent transaction after this one
        # started is not visible to it: the lookup misses it and the insert
        # collides with it. The default error is forced, as modules like
        # edi_exchange_tracking_queue_oca replace it.
        model_class = type(self.tracking_model)
        with (
            patch.object(
                model_class,
                "_edi_tracking_find",
                return_value=self.tracking_model.browse(),
            ),
            patch.object(
                model_class,
                "_edi_tracking_concurrent_create_error",
                lambda model, record, exchange_type, error: error,
            ),
            self.assertRaises(UniqueViolation),
        ):
            self.record.edi_payload_set_output({"name": "second"}, self.exchange_type)
        self.assertEqual(
            self.record.edi_payload_get_output(self.exchange_type), {"name": "first"}
        )

    def test_internal_user_can_store_payload(self):
        """An internal user can store and read the payload of a record."""
        user = new_test_user(self.env, login="edi_payload_user")
        record = self.record.with_user(user)
        record.edi_payload_set_output({"name": "by user"}, self.exchange_type)
        self.assertEqual(
            record.edi_payload_get_output(self.exchange_type), {"name": "by user"}
        )

    def test_has_changes_nothing_stored(self):
        """A record never exported has changes, whatever the payload."""
        self.assertTrue(
            self.record._edi_payload_has_changes({"name": "x"}, self.exchange_type)
        )
        self.assertTrue(self.record._edi_payload_has_changes({}, self.exchange_type))

    def test_has_changes_same_values(self):
        """A payload whose keys all hold the stored values has no changes."""
        self.record.edi_payload_set_output(
            {"name": "x", "qty": 1, "dim": {"l": 2}}, self.exchange_type
        )
        self.assertFalse(
            self.record._edi_payload_has_changes({"qty": 1}, self.exchange_type)
        )
        self.assertFalse(
            self.record._edi_payload_has_changes(
                {"name": "x", "dim": {"l": 2}}, self.exchange_type
            )
        )

    def test_has_changes_new_value_or_key(self):
        """A key with a new value, or not stored yet, is a change."""
        self.record.edi_payload_set_output({"name": "x", "qty": 1}, self.exchange_type)
        self.assertTrue(
            self.record._edi_payload_has_changes({"qty": 2}, self.exchange_type)
        )
        self.assertTrue(
            self.record._edi_payload_has_changes({"lot": "A"}, self.exchange_type)
        )
