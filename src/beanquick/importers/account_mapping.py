"""Keep importer account guesses that are open, and remember the first real mapping."""

from beanquick.importers.core.data import TransactionData
from beanquick.importers.rules import TransactionRule
from beanquick.importers.rules.rule_components import (
    Action,
    ActionType,
    Condition,
    ConditionsBlock,
    Field,
    LogicalOperator,
    Operator,
)


def account_if_open(name: str | None, open_accounts: set[str] | None) -> str | None:
    """Return the account when it is open. An empty open set means the ledger is unknown."""
    if name is None or not str(name).strip():
        return None
    stripped = str(name).strip()
    if not open_accounts:
        return stripped
    return stripped if stripped in open_accounts else None


def category_of(transaction: TransactionData) -> tuple[str, str] | None:
    """The statement category to map, or the payee when the file has no category."""
    metadata = transaction.metadata or {}
    if metadata.get("row_error"):
        return None
    original = metadata.get("original_row") or {}
    category = str(metadata.get("transaction_category") or original.get("交易分类") or "").strip()
    if category:
        return ("交易分类", category)
    payee = (transaction.payee or "").strip()
    if payee and payee not in {"Unknown", "Unknown Counterparty"}:
        return ("payee", payee)
    return None


def clear_unopened_accounts(row, open_accounts: set[str]) -> None:
    """Drop a guessed account that the ledger has not opened. The row stays visible."""
    if not open_accounts:
        return
    metadata = row.transaction_data.metadata
    if metadata is None:
        metadata = {}
        row.transaction_data.metadata = metadata
    if metadata.get("row_error"):
        return
    for field in ("source_account", "destination_account"):
        current = getattr(row, field, None)
        if current and current not in open_accounts:
            metadata["suggested_account"] = current
            setattr(row, field, None)
            metadata[field] = None


def mapping_rule(transaction: TransactionData, account: str) -> TransactionRule | None:
    """A rule that sends this category to an open account."""
    found = category_of(transaction)
    if found is None or not account or not account.strip():
        return None
    key, value = found
    if key == "交易分类":
        condition = Condition(None, Operator.EQUALS, value, original_row_key="交易分类")
    else:
        condition = Condition(Field.PAYEE, Operator.EQUALS, value)
    return TransactionRule(
        name=f"{value} -> {account.strip()}",
        conditions_block=ConditionsBlock(LogicalOperator.ALL, conditions=[condition]),
        actions=[Action(ActionType.SET_DESTINATION_ACCOUNT, {"account": account.strip()})],
    )


def rule_maps_category(rule: TransactionRule, key: str, value: str) -> bool:
    block = rule.conditions_block
    if block is None or len(block.conditions) != 1:
        return False
    condition = block.conditions[0]
    if key == "交易分类":
        return condition.field is None and condition.original_row_key == "交易分类" and condition.value == value
    return condition.field == Field.PAYEE and condition.value == value
