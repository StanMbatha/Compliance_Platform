"""
Regression tests for compliance expiry filtering.
"""

import pytest

from app.services.compliance_filters import matches_expiry_filter


@pytest.mark.parametrize(
    "days, selected_filter, expected",
    [
        (None, "All Expiry Dates", True),
        (-5, "All Expiry Dates", True),
        (100, "All Expiry Dates", True),

        (-1, "Already Expired", True),
        (-30, "Already Expired", True),
        (0, "Already Expired", False),
        (10, "Already Expired", False),
        (None, "Already Expired", False),

        (None, "No Expiry Date", True),
        (-1, "No Expiry Date", False),
        (30, "No Expiry Date", False),

        (0, "Expiring Within 30 Days", True),
        (15, "Expiring Within 30 Days", True),
        (30, "Expiring Within 30 Days", True),
        (31, "Expiring Within 30 Days", False),
        (-1, "Expiring Within 30 Days", False),
        (None, "Expiring Within 30 Days", False),

        (60, "Expiring Within 60 Days", True),
        (61, "Expiring Within 60 Days", False),
        (90, "Expiring Within 90 Days", True),
        (91, "Expiring Within 90 Days", False),
    ],
)
def test_expiry_filter(days, selected_filter, expected):
    assert matches_expiry_filter(days, selected_filter) is expected


def test_unknown_expiry_filter_is_rejected():
    with pytest.raises(ValueError, match="Unknown expiry filter"):
        matches_expiry_filter(10, "Invalid Filter")


@pytest.mark.parametrize(
    "category_name, selected_filter, expected",
    [
        ("First Aid", "All Categories", True),
        ("Fire Fighting", "All Categories", True),
        ("First Aid", "First Aid", True),
        ("First Aid", "Fire Fighting", False),
        ("Fire Fighting", "First Aid", False),
        ("Working at Heights", "Working at Heights", True),
        ("First Aid", "first aid", False),
    ],
)
def test_category_filter(category_name, selected_filter, expected):
    from app.services.compliance_filters import matches_category_filter

    assert matches_category_filter(
        category_name, selected_filter
    ) is expected
