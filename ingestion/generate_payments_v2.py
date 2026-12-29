"""Deterministic synthetic finance scenario; does not access the database.

The distributions are scenario assumptions, not measured credit risk.
The latent customer profile is for simulation diagnostics only.
"""

from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP
from functools import lru_cache
from math import log
from random import Random

VERSION = "finance-v2.0"
CENT = Decimal("0.01")

PROFILES = {
    # no receipt, permanently partial receipt, late first receipt, split full receipt
    "regular": (0.025, 0.045, 0.18, 0.12),
    "variable": (0.075, 0.12, 0.48, 0.19),
    "stressed": (0.20, 0.20, 0.68, 0.26),
}
INSTALLMENT_OPTIONS = (1, 2, 3, 6, 12)


def money(value):
    value = Decimal(str(value))
    if not value.is_finite():
        raise ValueError("Valor monetario nao finito")
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def cents(value):
    return int(money(value) * 100)


def from_cents(value):
    return Decimal(value).scaleb(-2)


@lru_cache(maxsize=65536)
def customer_profile(customer_key):
    """Stable, random latent profile; not an observable model feature."""
    rng = Random(f"{VERSION}:customer:{int(customer_key)}")
    return rng.choices(
        ("regular", "variable", "stressed"),
        weights=(70, 22, 8),
        k=1,
    )[0]


def amount_band(amount_usd):
    amount = Decimal(str(amount_usd))
    if amount <= Decimal("414.00"):
        return "ate_p25"
    if amount <= Decimal("1263.58"):
        return "p25_p50"
    if amount <= Decimal("2971.86"):
        return "p50_p75"
    if amount <= Decimal("5750.24"):
        return "p75_p90"
    if amount <= Decimal("15472.08"):
        return "p90_p99"
    return "acima_p99"


def installment_weights(band):
    return {
        "ate_p25": (70, 17, 8, 4, 1),
        "p25_p50": (48, 22, 16, 11, 3),
        "p50_p75": (28, 22, 25, 20, 5),
        "p75_p90": (15, 18, 24, 29, 14),
        "p90_p99": (10, 15, 25, 30, 20),
        "acima_p99": (8, 12, 22, 31, 27),
    }[band]


def split_cents(total_cents, count):
    if not 1 <= count <= total_cents:
        raise ValueError("Quantidade de parcelas invalida")
    base, remainder = divmod(total_cents, count)
    # Atribui a diferenca de centavos a ultima parcela.
    return [base] * (count - 1) + [base + remainder]


def partial_cents(total_cents, percentage):
    if total_cents == 1:
        return 1
    return max(1, min(total_cents - 1, total_cents * percentage // 100))


def delay_days(rng, profile, late_probability):
    if rng.random() >= late_probability:
        return rng.choice((-5, -3, -1, 0, 0, 0))
    # Faixas de atraso de um cenario sintetico.
    ranges = ((1, 10), (11, 30), (31, 60), (61, 120), (121, 180))
    weights = {
        "regular": (48, 32, 14, 5, 1),
        "variable": (27, 33, 23, 13, 4),
        "stressed": (14, 23, 30, 23, 10),
    }[profile]
    low, high = rng.choices(ranges, weights=weights, k=1)[0]
    return rng.randint(low, high)


def generate_order(
    order_key,
    customer_key,
    order_date,
    currency_code,
    total_amount_local,
    total_amount_usd,
    as_of,
):
    """Return installment and payment dictionaries compatible with raw columns.

    All installments are known at the order date; events after as_of are omitted.
    A later cutoff yields the SAME installments and extends the event ledger.
    Local amounts use integer cents internally, avoiding rounding residuals.
    """
    local = money(total_amount_local)
    usd = money(total_amount_usd)
    if local <= 0 or usd <= 0:
        raise ValueError("Valor do pedido invalido")
    if not currency_code:
        raise ValueError("Moeda obrigatoria")
    if order_date > as_of:
        return [], []

    rng = Random(f"{VERSION}:order:{int(order_key)}")
    profile = customer_profile(int(customer_key))
    never_p, partial_p, late_p, split_p = PROFILES[profile]
    # Mild, bounded amount effect. No demographics or observed future outcomes.
    pressure = min(0.08, max(0.0, 0.025 * log(float(usd) / 1263.58)))
    never_p += 0.35 * pressure
    partial_p += 0.25 * pressure

    local_cents = cents(local)
    count = min(
        local_cents,
        rng.choices(
            INSTALLMENT_OPTIONS, weights=installment_weights(amount_band(usd)), k=1
        )[0],
    )
    amounts = split_cents(local_cents, count)
    method = rng.choice(("credit_card", "debit_card", "bank_transfer"))

    installments, payments = [], []
    for number, amount in enumerate(amounts, start=1):
        due_date = order_date + timedelta(days=30 * (number - 1))
        # 5% promotional discounts; exact local currency cents.
        discount = (amount * 2 + 50) // 100 if rng.random() < 0.05 else 0
        discount = min(discount, amount - 1)
        payable = amount - discount
        installments.append({
            "order_key": order_key,
            "installment_number": number,
            "expected_amount": from_cents(amount),
            "discount_amount": from_cents(discount),
            "due_date": due_date,
            "currency_code": currency_code,
        })

        # The Jan/Dec increase is an explicit artificial scenario, not a claim
        # about real customer behavior or the Contoso company's financial data.
        seasonal = 0.04 if due_date.month in (1, 12) else 0.0
        late_probability = min(0.95, late_p + 0.80 * pressure + seasonal)
        behavior = rng.random()
        first_date = max(
            order_date, due_date + timedelta(days=delay_days(rng, profile, late_probability))
        )
        events = []
        if behavior >= never_p:
            if behavior < never_p + partial_p:
                events.append(("receipt", partial_cents(payable, rng.randint(35, 80)), first_date))
            elif payable > 1 and rng.random() < split_p:
                first = partial_cents(payable, rng.randint(40, 70))
                events.extend([
                    ("receipt", first, first_date),
                    ("receipt", payable - first, first_date + timedelta(days=rng.randint(3, 30))),
                ])
            else:
                events.append(("receipt", payable, first_date))

        # A negative movement reverses part of the last receipt, as in V1.
        if events and rng.random() < 0.03:
            _, paid, paid_date = events[-1]
            refund = min(paid, (paid * 20 + 50) // 100)
            if refund > 0:
                events.append(("refund", -refund, paid_date + timedelta(days=rng.randint(3, 15))))

        # Generate all outcomes BEFORE filtering by cutoff to preserve stable IDs.
        for sequence, (event_type, event_value, event_date) in enumerate(events, start=1):
            if event_date <= as_of:
                payments.append({
                    "payment_id": f"{order_key}-{number}-{sequence}",
                    "order_key": order_key,
                    "installment_number": number,
                    "payment_type": event_type,
                    "payment_amount": from_cents(event_value),
                    "payment_date": event_date,
                    "payment_method": method,
                    "currency_code": currency_code,
                })

    return installments, payments
