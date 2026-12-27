from fastapi import FastAPI, HTTPException

from api.database import query
from api.routers.commercial import router as commercial_router
from api.routers.financial import router as financial_router
from api.routers.receivables import router as receivables_router
from api.routers.quality import router as quality_router
from pathlib import Path
from fastapi.staticfiles import StaticFiles


app = FastAPI(
    title="Commerce Analytics API",
    description="API de indicadores comerciais e financeiros",
    version="0.4.0"
)


@app.get("/health")
def health():

    try:

        query("SELECT 1 AS status")

    except Exception:

        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        )

    return {
        "status": "ok",
        "service": "commerce_analytics",
        "database": "connected"
    }


app.include_router(commercial_router)
app.include_router(financial_router)
app.include_router(receivables_router)
app.include_router(quality_router)

FRONTEND_PATH = (
    Path(__file__).resolve().parents[1] / "frontend"
)

app.mount(
    "/dashboard",
    StaticFiles(
        directory=str(FRONTEND_PATH),
        html=True
    ),
    name="dashboard"
)