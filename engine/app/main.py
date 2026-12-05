from fastapi import FastAPI

from app.db import database_is_reachable

app = FastAPI(title="JustData analysis engine", version="0.1.0")


@app.get("/health")
def health() -> dict[str, object]:
    return {"status": "ok", "db": database_is_reachable()}
