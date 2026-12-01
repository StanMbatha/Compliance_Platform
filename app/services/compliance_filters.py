"""
Filtering helpers for compliance records.

Expiry filtering uses days remaining from the existing compliance engine.
"""


def matches_expiry_filter(days: int | None, selected_filter: str) -> bool:
    if selected_filter == "All Expiry Dates":
        return True

    if selected_filter == "Already Expired":
        return days is not None and days < 0

    if selected_filter == "No Expiry Date":
        return days is None

    limits = {
        "Expiring Within 30 Days": 30,
        "Expiring Within 60 Days": 60,
        "Expiring Within 90 Days": 90,
    }

    if selected_filter in limits:
        return days is not None and 0 <= days <= limits[selected_filter]

    raise ValueError(f"Unknown expiry filter: {selected_filter}")


def matches_category_filter(
    category_name: str,
    selected_filter: str,
) -> bool:
    if selected_filter == "All Categories":
        return True

    return category_name == selected_filter
