from fastapi import HTTPException


def build_filters(
    date_from=None,
    date_to=None,
    country_code=None,
    store_key=None,
    currency_code=None,
    date_column="d.calendar_date"
):

    if date_from and date_to and date_from > date_to:

        raise HTTPException(
            status_code=400,
            detail="Intervalo de datas invalido"
        )

    conditions = ["TRUE"]
    params = []

    if date_from:
        conditions.append(f"{date_column} >= %s")
        params.append(date_from)

    if date_to:
        conditions.append(f"{date_column} <= %s")
        params.append(date_to)

    if country_code:
        conditions.append("s.country_code = %s")
        params.append(country_code)

    if store_key is not None:
        conditions.append("m.store_key = %s")
        params.append(store_key)

    if currency_code:
        conditions.append("m.currency_code = %s")
        params.append(currency_code)

    return " AND ".join(conditions), params