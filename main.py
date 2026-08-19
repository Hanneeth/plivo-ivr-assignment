from fastapi import FastAPI
from config import settings

app = FastAPI(
    title="Plivo IVR System",
    description="FastAPI service for Plivo IVR System with OTP Authentication",
    version="1.0.0",
)


@app.on_event("startup")
async def startup_event():
    print("Plivo IVR System initialized.")
    print(f"Base Tunnel URL: {settings.NGROK_BASE_URL}")
