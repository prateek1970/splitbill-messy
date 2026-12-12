from app.currency_utils import format_paise, to_paise


def _split_shares(total_paise: int, count: int) -> list[int]:
    if total_paise % 100 == 0:
        base_rupees, remainder = divmod(total_paise // 100, count)
        return [(base_rupees + (1 if idx < remainder else 0)) * 100 for idx in range(count)]
    base_paise, remainder = divmod(total_paise, count)
    return [base_paise + (1 if idx < remainder else 0) for idx in range(count)]


def balances_for(expenses, members):
    balances = {member: 0 for member in members}
    for expense in expenses:
        total_paise = to_paise(expense["amount"])
        participants = expense["participants"] or list(members)
        shares = _split_shares(total_paise, len(participants))
        balances[expense["payer"]] += total_paise
        for person, share in zip(participants, shares, strict=True):
            balances[person] -= share
    return balances


def settle(expenses, members):
    balances = balances_for(expenses, members)
    debtors = [[-amount, name] for name, amount in balances.items() if amount < 0]
    creditors = [[amount, name] for name, amount in balances.items() if amount > 0]
    transfers = []
    i = 0
    j = 0
    while i < len(debtors) and j < len(creditors):
        owed, debtor = debtors[i]
        due, creditor = creditors[j]
        paid = min(owed, due)
        transfers.append({"from": debtor, "to": creditor, "amount": format_paise(paid)})
        debtors[i][0] -= paid
        creditors[j][0] -= paid
        if debtors[i][0] == 0:
            i += 1
        if creditors[j][0] == 0:
            j += 1
    return transfers
