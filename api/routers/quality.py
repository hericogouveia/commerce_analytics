import json

from pathlib import Path

from fastapi import APIRouter, HTTPException

from api.database import query


router = APIRouter(
    prefix="/api/qualidade",
    tags=["Qualidade de dados"]
)


ROOT = Path(__file__).resolve().parents[2]

QUALITY_FILE = (
    ROOT / "reporting" / "quality_summary.json"
)


@router.get("/resumo")
def resumo():

    try:

        return json.loads(
            QUALITY_FILE.read_text(encoding="utf-8")
        )

    except (OSError, json.JSONDecodeError):

        raise HTTPException(
            status_code=503,
            detail="Resumo de qualidade indisponivel"
        )


@router.get("/lotes")
def lotes():

    summary = resumo()

    if summary.get("schema_version") == 2:
        details = (summary.get("batches") or {}).get("details")
        if not isinstance(details, list) or not details:
            raise HTTPException(
                status_code=503,
                detail="Reconciliacao de lotes indisponivel na exportacao"
            )
        return details

    # Backward compatibility for the original complete-build summary.
    return reconcile_batches_live()


def reconcile_batches_live():
    """Fact-level reconciliation performed once during consolidated export."""

    return query("""
        WITH installments AS (

            SELECT
                payment_batch_id,
                COUNT(DISTINCT order_key)
                    AS actual_orders,

                COUNT(*)
                    AS actual_installments

            FROM dev_gold.fct_payment_installments

            GROUP BY payment_batch_id

        ),

        payments AS (

            SELECT
                payment_batch_id,
                COUNT(*) AS actual_payments

            FROM dev_gold.fct_payments

            GROUP BY payment_batch_id

        )

        SELECT
            b.source_batch_number AS batch_number,
            b.as_of AS as_of_date,

            b.order_count
                AS expected_orders,

            COALESCE(i.actual_orders, 0)
                AS actual_orders,

            b.installment_count
                AS expected_installments,

            COALESCE(i.actual_installments, 0)
                AS actual_installments,

            b.payment_count
                AS expected_payments,

            COALESCE(p.actual_payments, 0)
                AS actual_payments,

            (
                b.order_count = COALESCE(i.actual_orders, 0)

                AND b.installment_count =
                    COALESCE(i.actual_installments, 0)

                AND b.payment_count =
                    COALESCE(p.actual_payments, 0)
            ) AS reconciled,

            b.loaded_at

        FROM dev_silver.stg_commerce__payment_ingestion_batches b

        LEFT JOIN installments i
            ON b.payment_batch_id = i.payment_batch_id

        LEFT JOIN payments p
            ON b.payment_batch_id = p.payment_batch_id

        ORDER BY b.source_batch_number
    """)