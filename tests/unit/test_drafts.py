"""The warnings on an invoice draft's rows (REQ-001-PRS-F016) that no order of rows the fake
ERPNext saves shows."""

from typing import Any

from enterich.tools.drafts import row_warnings


# REQ-001-D127
def test_a_row_after_a_free_item_row_is_matched_with_its_own_given_row() -> None:
    rule = '["PRLE-0001"]'
    saved: list[dict[str, Any]] = [
        {"item_code": "SKU-1", "rate": 50.0, "is_free_item": 0, "pricing_rules": rule},
        {"item_code": "GIFT", "rate": 0.0, "is_free_item": 1, "pricing_rules": "PRLE-0001"},
        {"item_code": "SKU-2", "rate": 15.0, "is_free_item": 0, "pricing_rules": rule},
    ]
    given = [{"item_code": "SKU-1", "rate": 50}, {"item_code": "SKU-2", "rate": 19}]
    assert row_warnings({"items": saved}, given) == [
        "Row 2 (SKU-2): rate 19 was given, but ERPNext saved 15; a pricing rule set it."
    ]
