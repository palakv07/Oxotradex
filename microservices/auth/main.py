from fastapi import FastAPI

app = FastAPI()

@app.get("/health")
async def health():
    return {"status": "ok", "service": "auth"}

# Placeholder routes for registration and login can be added here.
