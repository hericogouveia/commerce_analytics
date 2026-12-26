from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
import random


CENT = Decimal("0.01")


def money(value):
    return Decimal(value).quantize(
        CENT,
        rounding=ROUND_HALF_UP
    )


def split_amount(total, installments):

    total = money(total)

    base = (
        total / installments
    ).quantize(CENT, rounding="ROUND_DOWN")

    amounts = [base] * installments

    amounts[-1] = total - sum(amounts[:-1])

    return amounts


def generate_order(
    order_key,
    order_date,
    currency_code,
    total_amount,
    as_of
):

    rng = random.Random(order_key)
    total_amount = money(total_amount)

    if total_amount <= 0:
        raise ValueError("Valor do pedido invalido")

    if order_date > as_of:
        return [], []

    installment_count = rng.choices(
        population=[1, 2, 3, 6, 12],
        weights=[40, 20, 20, 15, 5],
        k=1
    )[0]

    # Evita parcelas com valor inferior a um centavo.
    installment_count = min(
        installment_count,
        int(total_amount * 100)
    )

    amounts = split_amount(
        total_amount,
        installment_count
    )

    payment_method = rng.choice([
        "credit_card",
        "debit_card",
        "bank_transfer"
    ])

    installments = []
    payments = []

    for number, amount in enumerate(
        amounts,
        start=1
    ):

        due_date = order_date + timedelta(
            days=30 * (number - 1)
        )

        discount = Decimal("0.00")

        if rng.random() < 0.05:
            discount = money(
                amount * Decimal("0.02")
            )

        payable = amount - discount

        installments.append({
            "order_key": order_key,
            "installment_number": number,
            "expected_amount": amount,
            "discount_amount": discount,
            "due_date": due_date,
            "currency_code": currency_code
        })

        payment_behavior = rng.random()

        payment_date = max(
            order_date,
            due_date + timedelta(
                days=rng.choice([-3, 0, 0, 2, 7, 15])
            )
        )

        events = []

        if payment_behavior < 0.75:

            # Pagamento integral.
            events.append((
                "receipt",
                payable,
                payment_date
            ))

        elif payment_behavior < 0.85:

            # Pagamento parcial.
            events.append((
                "receipt",
                money(payable * Decimal("0.50")),
                payment_date
            ))

        elif payment_behavior < 0.95:

            # Dois recebimentos para a mesma parcela.
            first = money(
                payable * Decimal("0.50")
            )

            second = payable - first

            events.extend([
                ("receipt", first, payment_date),
                (
                    "receipt",
                    second,
                    payment_date + timedelta(days=10)
                )
            ])

        # Os 5% restantes nao recebem pagamento.

        events = [
            event for event in events
            if event[1] > 0
        ]

        if events and rng.random() < 0.03:

            last_event = events[-1]

            refund = money(
                last_event[1] * Decimal("0.20")
            )

            if refund > 0:
                events.append((
                    "refund",
                    -refund,
                    last_event[2] + timedelta(days=5)
                ))

        for sequence, event in enumerate(
            events,
            start=1
        ):

            event_type, value, event_date = event

            if event_date <= as_of:

                payments.append({
                    "payment_id": (
                        f"{order_key}-{number}-{sequence}"
                    ),
                    "order_key": order_key,
                    "installment_number": number,
                    "payment_type": event_type,
                    "payment_amount": value,
                    "payment_date": event_date,
                    "payment_method": payment_method,
                    "currency_code": currency_code
                })

    return installments, payments

if __name__ == "__main__":

    args = (
        13900000,
        date(2016, 5, 18),
        "USD",
        Decimal("1200.00"),
        date(2016, 9, 30)
    )

    installments, payments = generate_order(*args)

    print("PARCELAS")
    for row in installments:
        print(row)

    print("\nPAGAMENTOS")
    for row in payments:
        print(row)

    expected = sum(
        row["expected_amount"]
        for row in installments
    )

    discounts = sum(
        row["discount_amount"]
        for row in installments
    )

    received = sum(
        row["payment_amount"]
        for row in payments
    )

    balance = expected - discounts - received

    print("\nRESUMO")
    print("Previsto:", expected)
    print("Descontos:", discounts)
    print("Recebido:", received)
    print("Saldo:", balance)

    assert expected == Decimal("1200.00")

    assert sum(split_amount(
        Decimal("100.00"), 3
    )) == Decimal("100.00")

    assert generate_order(*args) == (
        installments,
        payments
    )

    print("\nTestes aprovados!")