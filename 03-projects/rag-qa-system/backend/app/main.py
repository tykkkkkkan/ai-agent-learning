from fastapi import FastAPI

app = FastAPI(title="考研院校招生信息问答", version="0.1.0")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}
