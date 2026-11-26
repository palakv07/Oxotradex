from fastapi import FastAPI

app = FastAPI()

@app.get("/health")
async def health():
    return {"status": "ok", "service": "market_data"}

# Placeholder for WebSocket endpoints.
