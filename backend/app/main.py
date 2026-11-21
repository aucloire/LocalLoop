from fastapi import FastAPI

app = FastAPI(title="LocalLoop API")


@app.get("/api/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}
