"""
VoiceAgent - the realtime phone agent core.

Pipeline per audio chunk:
    audio_in  -> STT  -> LLM  -> TTS  -> audio_out

This module is deliberately demo-friendly:
- STT: uses OpenAI Whisper if OPENAI_API_KEY is set, otherwise a mock echo
  transcriber (so the project boots and tests pass without any API keys).
- LLM: routed through utils.llm_provider (OpenRouter / Gemini / Fireworks / OpenAI).
- TTS: a minimal placeholder that returns silence bytes; swap in your provider
  of choice (ElevenLabs, Deepgram, Edge-TTS, etc.) when you're ready.
"""

from __future__ import annotations

import os
import logging
from typing import Optional

from constants import PHONE_AGENT_SYSTEM_PROMPT

logger = logging.getLogger(__name__)


class VoiceAgent:
    """
    A single-turn realtime phone agent.

    Each call of `respond(user_text)` does LLM -> text reply.
    `transcribe(audio_bytes)` and `synthesize(text)` are the STT / TTS seams.
    """

    def __init__(self, system_prompt: Optional[str] = None):
        self.system_prompt = system_prompt or PHONE_AGENT_SYSTEM_PROMPT
        self._openai_client = None
        if os.getenv("OPENAI_API_KEY"):
            try:
                from openai import OpenAI
                self._openai_client = OpenAI()
            except Exception as e:
                logger.warning(f"OpenAI client init failed, STT will mock: {e}")

    # ------------------------------------------------------------------
    # STT
    # ------------------------------------------------------------------
    def transcribe(self, audio_bytes: bytes) -> str:
        """
        Convert audio bytes to text.

        Uses Whisper if available, else returns a mock transcript so the
        demo runs offline.
        """
        if not audio_bytes:
            return ""

        if self._openai_client is not None:
            try:
                import io
                buf = io.BytesIO(audio_bytes)
                buf.name = "chunk.wav"
                result = self._openai_client.audio.transcriptions.create(
                    model="whisper-1",
                    file=buf,
                )
                return (result.text or "").strip()
            except Exception as e:
                logger.warning(f"Whisper STT failed, falling back to mock: {e}")

        # Offline fallback — lets smoke tests pass with no keys
        return "[mock transcript]"

    # ------------------------------------------------------------------
    # LLM
    # ------------------------------------------------------------------
    async def respond(self, user_text: str) -> str:
        """
        Run user_text through the LLM with the phone-agent system prompt.
        Returns a short spoken-style reply.
        """
        try:
            from utils.llm_provider import get_llm_provider
            provider = get_llm_provider()
            prompt = f"{self.system_prompt}\n\nCaller said: {user_text}\n\nYour short spoken reply:"
            reply = await provider.generate_text(prompt, max_tokens=120, temperature=0.5)
            return (reply or "").strip()
        except Exception as e:
            logger.warning(f"LLM provider unavailable, using canned reply: {e}")
            return "Thanks for calling SkyHop. Our system is briefly offline, please try again shortly."

    # ------------------------------------------------------------------
    # TTS
    # ------------------------------------------------------------------
    def synthesize(self, text: str) -> bytes:
        """
        Convert reply text into audio bytes.

        Demo placeholder: returns empty bytes. Wire in a real TTS provider
        (ElevenLabs, Deepgram Aura, Edge-TTS, etc.) when ready.
        """
        if not text:
            return b""
        # Placeholder audio payload — real TTS plugs in here.
        return b""

    # ------------------------------------------------------------------
    # Full turn
    # ------------------------------------------------------------------
    async def handle_turn(self, audio_bytes: bytes) -> tuple[str, str, bytes]:
        """
        One full realtime turn: audio -> text -> LLM -> reply -> audio.
        Returns (transcript, reply_text, reply_audio_bytes).
        """
        transcript = self.transcribe(audio_bytes)
        reply = await self.respond(transcript)
        audio_out = self.synthesize(reply)
        return transcript, reply, audio_out
