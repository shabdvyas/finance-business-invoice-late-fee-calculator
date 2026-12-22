"""Business invoice late-fee calculator.

Builds a GST invoice, applies grace periods and late-fee rules
(flat, percentage, or daily interest), ages a set of receivables,
and drafts a polite payment reminder.
"""
from dataclasses import dataclass, field
from datetime import date, timedelta


@dataclass
class LineItem:
    description: str
    quantity: float
    unit_price: float
    gst_pct: float = 18.0

    @property
    def amount(self):
        return self.quantity * self.unit_price

    @property
    def gst(self):
        return self.amount * self.gst_pct / 100


@dataclass
class Invoice:
    number: str
    client: str
    issue_date: date
    due_days: int = 15
    items: list = field(default_factory=list)
    paid: bool = False

    @property
    def due_date(self):
        return self.issue_date + timedelta(days=self.due_days)

    @property
    def subtotal(self):
        return sum(item.amount for item in self.items)

    @property
    def gst_total(self):
        return sum(item.gst for item in self.items)

    @property
    def total(self):
        return self.subtotal + self.gst_total

    def days_overdue(self, today):
        if self.paid:
            return 0
        return max(0, (today - self.due_date).days)


@dataclass
class LateFeePolicy:
    grace_days: int = 5
    monthly_interest_pct: float = 1.5     # on outstanding total
    flat_fee: float = 500                 # one-time after grace
    cap_pct_of_invoice: float = 25.0

    def fee(self, invoice, today):
        overdue = invoice.days_overdue(today)
        chargeable = overdue - self.grace_days
        if chargeable <= 0:
            return 0.0
        interest = invoice.total * self.monthly_interest_pct / 100 * chargeable / 30
        fee = self.flat_fee + interest
        cap = invoice.total * self.cap_pct_of_invoice / 100
        return round(min(fee, cap), 2)


def amount_due(invoice, policy, today):
    return round(invoice.total + policy.fee(invoice, today), 2)


def ageing_buckets(invoices, today):
    buckets = {"current": 0.0, "1-30 days": 0.0, "31-60 days": 0.0,
               "61-90 days": 0.0, "90+ days": 0.0}
    for inv in invoices:
        if inv.paid:
            continue
        overdue = inv.days_overdue(today)
        if overdue == 0:
            key = "current"
        elif overdue <= 30:
            key = "1-30 days"
        elif overdue <= 60:
            key = "31-60 days"
        elif overdue <= 90:
            key = "61-90 days"
        else:
            key = "90+ days"
        buckets[key] += inv.total
    return {k: round(v) for k, v in buckets.items()}


def reminder_message(invoice, policy, today):
    overdue = invoice.days_overdue(today)
    fee = policy.fee(invoice, today)
    tone = "gentle" if overdue <= 7 else "firm" if overdue <= 30 else "final"
    lines = [
        f"Subject: Payment reminder - Invoice {invoice.number} ({tone})",
        f"Hi {invoice.client} team,",
        f"Invoice {invoice.number} for Rs {invoice.total:,.0f} was due on "
        f"{invoice.due_date.isoformat()} and is {overdue} day(s) overdue.",
    ]
    if fee:
        lines.append(f"A late fee of Rs {fee:,.0f} applies, so the amount "
                     f"due is Rs {amount_due(invoice, policy, today):,.0f}.")
    lines.append("Please process the payment at the earliest. Thank you!")
    return "\n".join(lines)


def main():
    today = date(2026, 12, 22)
    policy = LateFeePolicy()
    invoices = [
        Invoice("INV-101", "Cafe Aroma", date(2026, 12, 10), 15,
                [LineItem("Website design", 1, 25000),
                 LineItem("Hosting setup", 1, 3000)]),
        Invoice("INV-102", "FitZone Gym", date(2026, 11, 20), 15,
                [LineItem("Social media reels", 8, 2000)]),
        Invoice("INV-103", "Hotel Pearl", date(2026, 10, 5), 30,
                [LineItem("Booking app", 1, 85000)]),
        Invoice("INV-104", "BookWorld", date(2026, 12, 1), 15,
                [LineItem("Logo design", 1, 6000)], paid=True),
    ]
    print(f"Receivables as of {today.isoformat()} "
          f"(grace {policy.grace_days}d, {policy.monthly_interest_pct}%/month "
          f"+ Rs {policy.flat_fee} flat, cap {policy.cap_pct_of_invoice}%)\n")
    for inv in invoices:
        status = "PAID" if inv.paid else f"{inv.days_overdue(today)}d overdue"
        print(f"{inv.number} {inv.client:<14} subtotal Rs {inv.subtotal:>8,.0f} "
              f"+ GST Rs {inv.gst_total:>7,.0f} = Rs {inv.total:>9,.0f} | "
              f"due {inv.due_date} | {status} | late fee Rs {policy.fee(inv, today):,.0f} "
              f"| due now Rs {amount_due(inv, policy, today):,.0f}")
    print("\nAgeing summary (unpaid):")
    for bucket, amount in ageing_buckets(invoices, today).items():
        print(f"  {bucket:<12} Rs {amount:,}")
    worst = max((i for i in invoices if not i.paid),
                key=lambda i: i.days_overdue(today))
    print("\nReminder draft for the oldest invoice:\n")
    print(reminder_message(worst, policy, today))

if __name__ == "__main__":
    main()
