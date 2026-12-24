def eligible_for_adoption(summary, has_contracts, today):
    """Use the account assignment only for customers without subscription records."""
    if summary["status"] not in ("Active", "Expiring"):
        return False
    if has_contracts:
        return summary["has_current_subscription"]
    renewal = summary["next_renewal"]
    return renewal is None or renewal >= today


def product_adoption(metrics):
    """Account IDs are unique across pages, even when customer names are identical."""
    members = {}
    labels = {}
    total = 0
    for account_id, account in metrics.items():
        if not account["adoption_eligible"]:
            continue
        total += 1
        for value in account["products"]:
            label = " ".join((value or "").split())
            if not label:
                continue
            key = label.casefold()
            labels.setdefault(key, label)
            members.setdefault(key, set()).add(account_id)

    rows = []
    for key in sorted(members, key=lambda k: (-len(members[k]), k)):
        ids = members[key]
        rows.append({
            "label": labels[key], "count": len(ids),
            "pct": round(len(ids) * 100 / total, 1),
            "customer_ids": sorted(ids),
        })
    return total, rows
