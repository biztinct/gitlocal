# -*- coding: utf-8 -*-

import json
import logging
from .base_provider import BaseAIProvider

_logger = logging.getLogger(__name__)


class OpenAIProvider(BaseAIProvider):
    """
    OpenAI provider for PayAI.
    Supports GPT-6 and earlier OpenAI chat models.
    """

    def __init__(self, config=None):
        super().__init__(config)
        self.api_key = self.config.get('api_key', '')
        self.model = self.config.get('model_name') or 'gpt-6-luna'
        self.timeout = self.config.get('timeout', 120)
        self.base_url = self.config.get('base_url', None)
        self._client = None  # Cache client instance

        if not self.api_key:
            _logger.warning("OpenAI API key not configured for PayAI")

    def _get_client(self):
        """Get OpenAI client instance (cached)."""
        if self._client is not None:
            return self._client
        try:
            from openai import OpenAI
            kwargs = {'api_key': self.api_key, 'timeout': self.timeout}
            if self.base_url:
                kwargs['base_url'] = self.base_url
            self._client = OpenAI(**kwargs)
            _logger.info("PayAI: Created OpenAI client, key_len=%d, model=%s",
                         len(self.api_key) if self.api_key else 0, self.model)
            return self._client
        except ImportError:
            raise ImportError(
                "OpenAI library not installed. Install with: pip install openai"
            )

    def _chat_options(self, max_tokens, temperature=None):
        if self.model.startswith('gpt-6'):
            # Luna and Sol can run small intent and connection checks without
            # spending their short output budget on reasoning.
            no_reasoning = self.model in ('gpt-6-luna', 'gpt-6-sol')
            effort = ('none' if no_reasoning else 'low') if max_tokens < 1000 else (
                'medium' if max_tokens >= 5000 else 'low')
            return dict(max_completion_tokens=max_tokens, reasoning_effort=effort)
        if self.model.startswith(('gpt-5', 'o1', 'o3', 'o4')):
            return dict(max_completion_tokens=max_tokens)
        options = dict(max_tokens=max_tokens)
        if temperature is not None:
            options['temperature'] = temperature
        return options

    def generate_text(self, prompt, max_tokens=2000, temperature=0.7, **kwargs):
        """Generate text using OpenAI Chat Completions API."""
        try:
            client = self._get_client()
            response = client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                **self._chat_options(max_tokens, temperature),
            )
            return response.choices[0].message.content
        except Exception as e:
            _logger.error(f"OpenAI generation error: {e}")
            raise

    def generate_chat(self, messages, max_tokens=2000, temperature=0.7, **kwargs):
        """Generate chat completion from message history."""
        try:
            client = self._get_client()

            # Convert to OpenAI format
            openai_messages = []
            for msg in messages:
                role = msg.get('role', 'user')
                if role not in ('system', 'user', 'assistant'):
                    role = 'user'
                openai_messages.append({
                    'role': role,
                    'content': msg.get('content', ''),
                })

            response = client.chat.completions.create(
                model=self.model, messages=openai_messages,
                **self._chat_options(max_tokens, temperature),
            )
            return response.choices[0].message.content
        except Exception as e:
            _logger.error(f"OpenAI chat error: {e}")
            raise

    def is_available(self):
        """Check if OpenAI is available."""
        return bool(self.api_key)

    def generate_tools(self, messages, tools, max_tokens=300, temperature=0.0):
        """PAYAI P1 — `tools=[…], tool_choice="auto"`; first call only."""
        client = self._get_client()
        oa_messages = []
        for msg in messages:
            role = msg.get('role', 'user')
            if role not in ('system', 'user', 'assistant'):
                role = 'user'
            oa_messages.append({'role': role, 'content': msg.get('content', '')})
        functions = [dict(name=t['name'], description=t.get('description', ''),
                          parameters=t.get('parameters') or {'type': 'object', 'properties': {}})
                     for t in tools]
        if self.model.startswith('gpt-6') and self.model not in ('gpt-6-luna', 'gpt-6-sol'):
            # Reasoning-only GPT-6 models require Responses for tool calling.
            # Keep the existing single-call, non-strict schema and no server storage.
            response = client.responses.create(
                model=self.model, input=oa_messages, store=False, parallel_tool_calls=False,
                reasoning={'effort': 'low'}, max_output_tokens=max_tokens,
                tools=[dict(f, type='function', strict=False) for f in functions],
                tool_choice='auto',
            )
            fn = next((item for item in response.output if item.type == 'function_call'), None)
            if not fn:
                return None
        else:
            options = self._chat_options(max_tokens, temperature)
            if self.model in ('gpt-6-luna', 'gpt-6-sol'):
                options['reasoning_effort'] = 'none'
            response = client.chat.completions.create(
                model=self.model, messages=oa_messages, tool_choice='auto',
                tools=[{'type': 'function', 'function': f} for f in functions], **options,
            )
            calls = getattr(response.choices[0].message, 'tool_calls', None) or []
            if not calls:
                return None
            fn = calls[0].function
        try:
            args = json.loads(fn.arguments or '{}')
        except (TypeError, ValueError):
            args = {}
        return {'tool_name': fn.name, 'arguments': args if isinstance(args, dict) else {}}

    def generate_json(self, messages, model=None, max_tokens=400):
        """PAYAI DESK P2 — one chat call, with the usage block kept."""
        me = self._for_model(model)
        response = me._get_client().chat.completions.create(
            model=me.model,
            messages=[{'role': m.get('role') if m.get('role') in ('system', 'assistant')
                       else 'user', 'content': m.get('content', '')} for m in messages],
            **me._chat_options(max_tokens, 0),
        )
        usage = getattr(response, 'usage', None)
        details = getattr(usage, 'prompt_tokens_details', None)
        return self._json_result(
            response.choices[0].message.content, getattr(usage, 'prompt_tokens', 0),
            getattr(usage, 'completion_tokens', 0), getattr(details, 'cached_tokens', None))

    # --- Vision (document OCR) — additive, C18.6 -------------------------
    def supports_vision(self):
        return True

    def generate_vision(self, prompt, images, max_tokens=1500, **kwargs):
        """Vision via Chat Completions image_url data-URI content parts.

        OpenAI's chat endpoint does not read application/pdf directly — the
        caller (biz.doc.ocr) gates PDFs on accepts_pdf() (False here) and
        surfaces a clear message rather than half-working (§5.6)."""
        try:
            client = self._get_client()
            content = [{"type": "text", "text": prompt}]
            for img in images or []:
                mime = img.get('mime', 'image/png')
                if mime == 'application/pdf':
                    raise ValueError(
                        "OpenAI vision cannot read PDFs directly — supply page images.")
                content.append({
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:{mime};base64,{img.get('data_b64', '')}",
                    },
                })
            response = client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": content}],
                **self._chat_options(max_tokens),
            )
            return response.choices[0].message.content
        except Exception as e:
            _logger.error(f"OpenAI vision error: {e}")
            raise

    def transcribe_audio(self, audio_bytes, language=None, filename='voice_recording.webm',
                         prompt=None):
        """
        Transcribe audio to text using OpenAI Whisper API.

        Args:
            audio_bytes: Raw audio file bytes (webm, mp4, ogg, ...)
            language: 'en' / 'vi' to force one language. ONECHAT OC3: None
                (the default) sends NO language at all, so the service
                detects it — forcing English turned Vietnamese speech into
                garbled English (ledger OC15).
            filename: what the service is told the file is called; it reads
                the container from the extension (WebM from Chrome, MP4 from
                Safari). The caller picks it from a fixed table.
            prompt: a short hint of product words (nouns only), or None.

        Returns:
            str: Transcribed text
        """
        try:
            import io
            client = self._get_client()

            # Wrap bytes in a file-like object with a name
            audio_file = io.BytesIO(audio_bytes)
            audio_file.name = filename or "voice_recording.webm"

            kwargs = {"model": "whisper-1", "file": audio_file}
            if language:
                kwargs["language"] = language
            if prompt:
                kwargs["prompt"] = prompt
            response = client.audio.transcriptions.create(**kwargs)
            text = response.text.strip()
            # COUNTS ONLY. The transcript is what a person said — often a
            # colleague's name and their pay — and a log line is kept far
            # longer than the answer it led to (ledger OC6).
            _logger.info("PayAI Whisper: transcribed %d bytes into %d characters",
                         len(audio_bytes), len(text))
            return text
        except Exception as e:
            _logger.error("PayAI Whisper transcription error: %s", e)
            raise

    def text_to_speech(self, text, voice='alloy'):
        """
        Convert text to speech using OpenAI TTS API.

        Args:
            text: Text to synthesize (max ~4096 chars)
            voice: Voice preset: alloy, echo, fable, onyx, nova, shimmer

        Returns:
            bytes: MP3 audio bytes
        """
        try:
            client = self._get_client()
            # Truncate long text for TTS
            tts_text = text[:4000] if len(text) > 4000 else text

            response = client.audio.speech.create(
                model="tts-1",
                voice=voice,
                input=tts_text,
            )
            audio_bytes = response.content
            _logger.info("PayAI TTS: generated %d bytes audio for %d chars",
                         len(audio_bytes), len(tts_text))
            return audio_bytes
        except Exception as e:
            _logger.error("PayAI TTS error: %s", e)
            raise
