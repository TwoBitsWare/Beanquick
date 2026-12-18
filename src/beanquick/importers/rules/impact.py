"""What a rule would change in the current import before it is saved."""

from dataclasses import dataclass
from typing import Any

from beanquick.importers.rules import TransactionRule
from beanquick.importers.rules.rule_components import ActionType


@dataclass(frozen=True)
class RuleImpact:
    """Match, overwrite, and conflict counts for one unsaved rule."""

    matched: int
    total: int
    overwritten: int
    conflict_names: tuple[str, ...]

    @property
    def needs_confirmation(self) -> bool:
        return self.overwritten > 0 or bool(self.conflict_names)

    def sentence(self) -> str:
        parts = [f"Matches {self.matched} of {self.total} rows."]
        if self.overwritten:
            noun = "row" if self.overwritten == 1 else "rows"
            verb = "has" if self.overwritten == 1 else "have"
            parts.append(
                f"Overwrites {self.overwritten} {noun} that already {verb} a different value."
            )
        else:
            parts.append("Overwrites no rows.")
        if self.conflict_names:
            parts.append(f"Conflicts with {', '.join(self.conflict_names)}.")
        else:
            parts.append("No conflicting rules.")
        return " ".join(parts)


_REPLACEMENTS = {
    ActionType.SET_SOURCE_ACCOUNT: ("source_account", "account"),
    ActionType.SET_DESTINATION_ACCOUNT: ("destination_account", "account"),
    ActionType.SET_PAYEE: ("payee", "payee"),
    ActionType.SET_NARRATION: ("narration", "narration"),
}


def _current_value(transaction: Any, field_name: str) -> str:
    if field_name in ("payee", "narration"):
        value = getattr(transaction.transaction_data, field_name, None)
    else:
        value = getattr(transaction, field_name, None)
    return str(value).strip() if value else ""


def overwrites_row(rule: TransactionRule, transaction: Any) -> bool:
    """A row is overwritten when an action would replace a different existing value."""
    if not rule.matches(transaction.transaction_data):
        return False
    for action in rule.actions:
        spec = _REPLACEMENTS.get(action.action_type)
        if spec is None:
            continue
        field_name, parameter = spec
        new_value = str(action.parameters.get(parameter, "")).strip()
        current = _current_value(transaction, field_name)
        if current and new_value and current != new_value:
            return True
    return False


def impact_for_rule(engine, rule: TransactionRule, transactions: list[Any]) -> RuleImpact:
    """Use the engine's preview and conflict check, plus the overwrite count."""
    conflicts = engine.detect_rule_conflicts_for_new_rule(rule)
    names = tuple(dict.fromkeys(existing.name for _new, existing, _description in conflicts))
    if not transactions:
        return RuleImpact(0, 0, 0, names)

    preview = engine.preview_rule_impact(rule, transactions)
    if preview.get("validation_errors"):
        return RuleImpact(0, preview["total_transactions"], 0, names)

    overwritten = sum(1 for transaction in transactions if overwrites_row(rule, transaction))
    return RuleImpact(
        matched=preview["matching_transactions"],
        total=preview["total_transactions"],
        overwritten=overwritten,
        conflict_names=names,
    )
