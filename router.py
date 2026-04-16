"""
FastAPI router for the realtime phone agent.

Endpoints:
    GET  /phone/health    -> health check
    GET  /phone/          -> simple HTML landing page explaining how to connect
    POST /phone/turn      -> text-in / text-out agent turn (for smoke-testing
                             the LLM path without a WebRTC client)

The FastRTC Stream is mounted onto the FastAPI app at /phone/webrtc via
`mount_webrtc(app)` (called from main.py).
"""

from __future__ import annotations

import logging
from fastapi import APIRouter
from fastapi.responses import HTMLResponse

from models import ServiceInfo, TranscribeRequest, TranscribeResponse
from agent import VoiceAgent

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/phone", tags=["realtime-phone-agent"])

# Detect fastrtc once
try:
    import fastrtc  # type: ignore
    FASTRTC_AVAILABLE = True
except Exception as e:  # ImportError or downstream issue
    fastrtc = None
    FASTRTC_AVAILABLE = False
    logger.warning(f"fastrtc not available: {e}")

_agent = VoiceAgent()


# ---------------------------------------------------------------------------
# Landing page
# ---------------------------------------------------------------------------
LANDING_HTML = """<!doctype html>
<html>
<head>
  <meta charset="utf-8"/>
  <title>Realtime Phone Agent (FastRTC)</title>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 720px; margin: 40px auto; padding: 0 16px; color: #1C1917; background: #FAFAF9; }
    code { background: #eee; padding: 2px 6px; border-radius: 4px; }
    h1 { color: #047857; }
    .pill { display: inline-block; background: #047857; color: white; padding: 2px 8px; border-radius: 12px; font-size: 12px; }
  </style>
</head>
<body>
  <h1>Realtime Phone Agent</h1>
  <p><span class="pill">FastRTC + FastAPI</span></p>
  <p>This service runs a low-latency realtime phone voice agent over WebRTC using the FastRTC library.</p>
  <h2>How to connect</h2>
  <ol>
    <li>Start the server: <code>make run</code></li>
    <li>Open the WebRTC client and point it at <code>/phone/webrtc</code></li>
    <li>Speak into your mic — audio is streamed chunk-by-chunk to the agent.</li>
  </ol>
  <h2>Endpoints</h2>
  <ul>
    <li><code>GET  /phone/health</code> — service health</li>
    <li><code>GET  /phone/</code> — this page</li>
    <li><code>POST /phone/turn</code> — text-in, text-out test of the LLM path</li>
    <li><code>/phone/webrtc</code> — FastRTC Stream mount (audio in/out)</li>
  </ul>
  <p>Built by <a href="https://learnwithparam.com">learnwithparam.com</a>.</p>
</body>
</html>
"""


@router.get("/", response_class=HTMLResponse)
async def landing():
    return HTMLResponse(LANDING_HTML)


@router.get("/health", response_model=ServiceInfo)
async def health_check():
    return ServiceInfo(
        status="ok",
        service="realtime-phone-agents-fastrtc",
        description="Realtime phone agent using FastRTC for WebRTC audio streaming",
        fastrtc_available=FASTRTC_AVAILABLE,
        webrtc_mount="/phone/webrtc",
    )


@router.post("/turn", response_model=TranscribeResponse)
async def run_turn(req: TranscribeRequest):
    """
    Run one text-in / text-out agent turn.

    Useful for testing the LLM path without a WebRTC client.
    """
    reply = await _agent.respond(req.text)
    return TranscribeResponse(reply=reply, caller_name=req.caller_name or "Caller")


# ---------------------------------------------------------------------------
# FastRTC mount
# ---------------------------------------------------------------------------
def mount_webrtc(app) -> None:
    """
    Mount the FastRTC Stream onto the FastAPI app at /phone/webrtc.

    No-op if fastrtc is not installed, so the rest of the API still boots.
    """
    if not FASTRTC_AVAILABLE:
        logger.info("Skipping FastRTC mount (library not installed)")
        return

    try:
        from fastrtc import Stream, ReplyOnPause  # type: ignore
        import asyncio

        async def _audio_handler(audio_chunk):
            """Called by FastRTC on each incoming audio chunk/utterance."""
            try:
                audio_bytes = audio_chunk if isinstance(audio_chunk, (bytes, bytearray)) else bytes(audio_chunk)
            except Exception:
                audio_bytes = b""
            transcript, reply, audio_out = await _agent.handle_turn(audio_bytes)
            logger.info(f"[phone] transcript={transcript!r} reply={reply!r}")
            yield audio_out

        stream = Stream(handler=ReplyOnPause(_audio_handler), modality="audio", mode="send-receive")
        stream.mount(app, path="/phone/webrtc")
        logger.info("FastRTC Stream mounted at /phone/webrtc")
    except Exception as e:
        logger.warning(f"Failed to mount FastRTC Stream: {e}")
