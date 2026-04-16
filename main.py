from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from router import router, mount_webrtc

app = FastAPI(
    title="Realtime Phone Agents with FastRTC",
    description="Build a realtime phone voice agent using FastRTC (WebRTC) for low-latency audio streaming",
    version="1.0.0",
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(router)

# Mount the FastRTC Stream onto the FastAPI app (optional - only if fastrtc installed)
mount_webrtc(app)


@app.get("/")
async def root():
    return {"service": "realtime-phone-agents-fastrtc", "docs": "/docs", "phone": "/phone/"}
