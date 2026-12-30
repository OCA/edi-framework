import {registry} from "@web/core/registry";
import {standardFieldProps} from "@web/views/fields/standard_field_props";
import {useService} from "@web/core/utils/hooks";

const {Component} = owl;

export class EdiConfigurationWidget extends Component {
    static props = {...standardFieldProps};
    async setup() {
        super.setup();
        this.orm = useService("orm");
        this.action = useService("action");
    }
    async onClick(ev, rule) {
        ev.preventDefault();
        ev.stopPropagation();
        var typeId = rule.type.id;
        const action = await this.orm.call(
            this.props.record.resModel,
            "edi_create_exchange_record",
            [[this.props.record.resId], typeId],
            {
                context: {
                    ...this.props.record.context,
                    edi_exchange_type_rule_id: rule.id,
                },
            }
        );
        this.action.doAction(action);
    }
    get info() {
        return this.props.record.data[this.props.name];
    }
}

EdiConfigurationWidget.template = "edi_core_oca.EdiConfigurationWidget";

registry.category("fields").add("edi_configuration", {
    component: EdiConfigurationWidget,
});
