# Copyright 2024 Camptocamp SA
# @author Simone Orsi <simahawk@gmail.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

import datetime
import logging

import pytz

from odoo import api, exceptions, fields, models
from odoo.fields import Domain
from odoo.tools import DotDict, safe_eval

_logger = logging.getLogger(__name__)


def date_to_datetime(dt):
    """Convert date to datetime."""
    if isinstance(dt, datetime.date):
        return datetime.datetime.combine(dt, datetime.datetime.min.time())
    return dt


def to_utc(dt):
    """Convert date or datetime to UTC."""
    # Gracefully convert to datetime if needed 1st
    return date_to_datetime(dt).astimezone(pytz.UTC)


class EdiConfiguration(models.Model):
    _name = "edi.configuration"
    _description = """
        This model is used to configure EDI (Electronic Data Interchange) flows.
        It allows users to create their own configurations, which can be tailored
        to meet the specific needs of their business processes.
    """

    name = fields.Char(required=True)
    active = fields.Boolean(default=True)
    description = fields.Char(help="Describe what the conf is for")
    backend_id = fields.Many2one(comodel_name="edi.backend")
    # Field `type_id` is not a mandatory field because we will create 2 common confs
    # for EDI (`send_via_email` and `send_via_edi`). So type_id is
    # a mandatory field will create unwanted data for users when installing this module.
    type_id = fields.Many2one(
        string="Exchange Type",
        comodel_name="edi.exchange.type",
        ondelete="cascade",
        bypass_search_access=True,
        index=True,
    )
    model_id = fields.Many2one(
        "ir.model",
        string="Model",
        help="Model the conf applies to. Leave blank to apply for all models",
    )
    model_name = fields.Char(
        related="model_id.model", store=True, string="Model tech name"
    )
    trigger_id = fields.Many2one(
        comodel_name="edi.configuration.trigger",
        help="Trigger that activates this configuration",
        domain="['|', ('model_id', '=', model_id), ('model_id', '=', False)]",
    )
    trigger = fields.Char(related="trigger_id.code")
    snippet_before_do = fields.Text(
        help="Snippet to validate the state and collect records to do",
    )
    snippet_do = fields.Text(
        help="""Used to do something specific here.
        Receives: operation, edi_action, vals, old_vals.""",
    )
    # You can use this to avoid component events ;)
    is_global = fields.Boolean(
        string="Global Configuration",
        help="If checked, this configuration will be executed for all records, "
        "regardless of the partner relation.",
        default=False,
    )

    @api.constrains("backend_id", "type_id")
    def _constrains_backend(self):
        for rec in self:
            if not rec.backend_id:
                continue
            if rec.type_id.backend_id:
                if rec.type_id.backend_id != rec.backend_id:
                    raise exceptions.ValidationError(
                        self.env._("Backend must match with exchange type's backend!")
                    )
            elif rec.type_id:
                if rec.type_id.backend_type_id != rec.backend_id.backend_type_id:
                    raise exceptions.ValidationError(
                        self.env._(
                            "Backend type must match with exchange type's backend type!"
                        )
                    )

    # TODO: This function is also available in `edi_exchange_template`.
    # Consider adding this to util or mixin
    def _code_snippet_valued(self, snippet):
        snippet = snippet or ""
        return bool(
            [
                not line.startswith("#")
                for line in (snippet.splitlines())
                if line.strip("")
            ]
        )

    @staticmethod
    def _date_to_string(dt, utc=True):
        if not dt:
            return ""
        if utc:
            dt = to_utc(dt)
        return fields.Date.to_string(dt)

    @staticmethod
    def _datetime_to_string(dt, utc=True):
        if not dt:
            return ""
        if utc:
            dt = to_utc(dt)
        return fields.Datetime.to_string(dt)

    def _time_utils(self):
        return {
            "datetime": safe_eval.datetime,
            "dateutil": safe_eval.dateutil,
            "time": safe_eval.time,
            "utc_now": fields.Datetime.now(),
            "date_to_string": self._date_to_string,
            "datetime_to_string": self._datetime_to_string,
            "time_to_string": lambda dt: dt.strftime("%H:%M:%S") if dt else "",
        }

    def _get_code_snippet_eval_context(self):
        """Prepare the context used when evaluating python code

        :returns: dict -- evaluation context given to safe_eval
        """
        ctx = {
            "env": self.env,
            "uid": self.env.uid,
            "user": self.env.user,
            "DotDict": DotDict,
            "conf": self,
        }
        ctx.update(self._time_utils())
        return ctx

    def _evaluate_code_snippet(self, snippet, **render_values):
        if not self._code_snippet_valued(snippet):
            return {}
        eval_ctx = dict(render_values, **self._get_code_snippet_eval_context())
        safe_eval.safe_eval(snippet, eval_ctx, mode="exec")
        result = eval_ctx.get("result", {})
        if not isinstance(result, dict):
            return {}
        return result

    def edi_exec_snippet_before_do(self, record, **kwargs):
        self.ensure_one()
        # Execute snippet before do
        vals_before_do = self._evaluate_code_snippet(
            self.snippet_before_do, record=record, **kwargs
        )

        # Prepare data
        vals = {
            "todo": vals_before_do.get("todo", True),
            "conf": self,
            "snippet_do_vars": vals_before_do.get("snippet_do_vars", False),
            "event_only": vals_before_do.get("event_only", False),
            "tracked_fields": vals_before_do.get("tracked_fields", False),
            "edi_action": vals_before_do.get("edi_action", False),
        }
        return vals

    def edi_exec_snippet_do(self, record, **kwargs):
        self.ensure_one()
        if self.trigger == "disabled":
            return False

        old_value = kwargs.get("old_vals", {}).get(record.id, {})
        new_value = kwargs.get("vals", {}).get(record.id, {})
        vals = {
            "todo": True,
            "conf": self,
            "record": record,
            "operation": kwargs.get("operation", False),
            "edi_action": kwargs.get("edi_action", False),
            "old_value": old_value,
            "vals": new_value,
        }
        if self.snippet_before_do:
            before_do_vals = self.edi_exec_snippet_before_do(record, **kwargs)
            vals.update(before_do_vals)
        if vals["todo"]:
            return self._evaluate_code_snippet(self.snippet_do, **vals)
        return True

    @api.model
    def _get_usable_type_domain(self):
        """Exclude the configurations of an archived exchange type.

        No exchange record can be created for an archived type. A configuration
        without a type is not bound to any exchange, so it is always usable.
        """
        return Domain("type_id", "=", False) | Domain("type_id.active", "=", True)

    def edi_get_conf(self, trigger, backend=None):
        domain = Domain("trigger", "=", trigger) & self._get_usable_type_domain()
        if backend:
            domain &= Domain("backend_id", "=", backend.id)
        else:
            # We will only get confs that have backend_id = False
            # or are equal to self.type_id.backend_id.id
            backend_ids = self.mapped("type_id.backend_id.id")
            backend_ids.append(False)
            domain &= Domain("backend_id", "in", backend_ids)
        return self.filtered_domain(domain)

    @api.model
    def edi_get_conf_global(self, exchange_record, trigger):
        """Return active global configurations matching the given event.

        Unlike :meth:`edi_get_conf` -- which runs on a recordset of
        configurations already linked to a partner -- global configurations
        are not bound to any partner. We therefore have to derive the
        filtering keys from the originating exchange record:

        * ``trigger`` must match the event code
        * ``is_global`` must be True
        * ``type_id`` must match the exchange type or be empty (applies to all)
        * ``backend_id`` must match the backend or be empty (applies to all)
        * ``model_name`` must match the related record model or be empty
          (applies to all)
        """
        related_model = exchange_record.model
        model_options = [False]
        if related_model:
            model_options.append(related_model)
        domain = [
            ("trigger", "=", trigger),
            ("is_global", "=", True),
            ("type_id", "in", [exchange_record.type_id.id, False]),
            ("backend_id", "in", [exchange_record.backend_id.id, False]),
            ("model_name", "in", model_options),
        ]
        return self.search(domain)

    @api.model
    def _cron_run_by_trigger(self, trigger_code):
        """Execute every configuration listening to a scheduled trigger.

        Scheduled triggers carry no originating record: the scheduled action
        knows the trigger code and nothing else. A global configuration is
        therefore executed once, bound to nothing; any other one is executed
        against each of the records subscribed to it.
        """
        domain = Domain("trigger", "=", trigger_code) & self._get_usable_type_domain()
        for conf in self.search(domain):
            if not conf.model_name:
                # Event triggers fall back on the record that fired them, a
                # scheduled one has none. Without a model there is not even an
                # empty recordset to hand over to the snippet.
                _logger.warning(
                    "Scheduled EDI configuration %s has no model: skipped.",
                    conf.display_name,
                )
                continue
            if conf.is_global:
                # A global configuration is bound to no relation, so there is
                # nothing to resolve: the snippet runs once and selects the
                # records it works on by itself.
                conf.edi_exec_snippet_do(self.env[conf.model_name])
                continue
            for record in conf._get_records(self.env[conf.model_name]):
                conf.edi_exec_snippet_do(record)

    def _get_records(self, model):
        """Return the records of ``model`` subscribed to this configuration.

        A record subscribes to a configuration through a many2many declared on
        its own model -- there may be several such relations, one per EDI flow,
        and a model holding none yields no record.
        """
        self.ensure_one()
        return model.search(
            Domain.OR(
                Domain(fname, "in", self.ids)
                for fname, field in model._fields.items()
                if field.type == "many2many" and field.comodel_name == self._name
            )
        )

    def action_view_partners(self):
        partners = self._get_records(self.env["res.partner"])
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Partners"),
            "res_model": "res.partner",
            "view_mode": "list,form",
            "domain": [("id", "in", partners.ids)],
        }
