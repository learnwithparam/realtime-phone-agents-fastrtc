from pydantic import BaseModel
from typing import Optional


class ServiceInfo(BaseModel):
    """Health check response"""
    status: str
    service: str
    description: str
    fastrtc_available: bool
    webrtc_mount: str


class TranscribeRequest(BaseModel):
    """Test request for the text-in / text-out agent path (no audio)"""
    text: str
    caller_name: Optional[str] = "Caller"


class TranscribeResponse(BaseModel):
    """Agent reply as plain text"""
    reply: str
    caller_name: str
