from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

app = FastAPI(
    title="M-PAY API",
    description="Educational simulated wallet — authentication and payments not implemented yet.",
    version="0.1.0",
)


@app.get("/api/health", tags=["System"])
def health() -> dict[str, str]:
    return {"status": "ok", "service": "m-pay"}


# Same-origin frontend; no React, Node.js build tool, or external service API.
FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
