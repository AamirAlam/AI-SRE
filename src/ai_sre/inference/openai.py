import re
from typing import Literal

import httpx

from ai_sre.inference.model import (
    MAX_OUTPUT_TOKENS,
    ModelRequest,
    ModelResult,
    Price,
    Usage,
    retry_after,
)


class OpenAI:
    adapter: Literal["openai-v1"] = "openai-v1"

    def __init__(self, client: httpx.AsyncClient, model: str, price: Price):
        self.client = client
        self.model = model
        self.price = price

    async def complete(self, request: ModelRequest) -> ModelResult:
        try:
            response = await self.client.post(
                "https://api.openai.com/v1/responses",
                json={
                    "model": self.model,
                    "instructions": request.instructions,
                    "input": request.evidence,
                    "max_output_tokens": MAX_OUTPUT_TOKENS,
                    "store": False,
                    "text": {
                        "format": {
                            "type": "json_schema",
                            "name": "investigation",
                            "strict": True,
                            "schema": request.response_type.model_json_schema(),
                        }
                    },
                },
            )
        except httpx.TimeoutException:
            return ModelResult("timeout")
        except httpx.RequestError:
            return ModelResult("provider_unavailable")

        value = response.headers.get("x-request-id", "")
        request_id = value if re.fullmatch(r"req_[A-Za-z0-9]{1,96}", value) else None
        empty = Usage(input_tokens=0, output_tokens=0)
        if response.status_code == 429:
            return ModelResult(
                "rate_limited",
                empty,
                request_id,
                retry_after(response.headers.get("retry-after", "")),
            )
        if response.status_code in {401, 403}:
            return ModelResult("authentication_failed", empty, request_id)
        if response.status_code in {400, 404, 413, 422}:
            return ModelResult("rejected", empty, request_id)
        if response.status_code != 200:
            return ModelResult("provider_unavailable", request_id=request_id)
        return self._parse(response, request, request_id)

    def _parse(
        self, response: httpx.Response, request: ModelRequest, request_id: str | None
    ) -> ModelResult:
        try:
            body = response.json()
            if body["model"] != self.model:
                return ModelResult("usage_unknown", request_id=request_id)
            tokens = body["usage"]
            # OpenAI input_tokens includes cached input, and output_tokens includes
            # reasoning tokens. Charge all input at the full configured rate.
            usage = Usage(
                input_tokens=tokens["input_tokens"],
                output_tokens=tokens["output_tokens"],
            )
        except (KeyError, TypeError, ValueError):
            return ModelResult("usage_unknown", request_id=request_id)

        status = body.get("status")
        if status == "incomplete":
            incomplete = body.get("incomplete_details")
            reason = incomplete.get("reason") if isinstance(incomplete, dict) else None
            if reason == "max_output_tokens":
                return ModelResult("truncated", usage, request_id, 1)
            if reason == "content_filter":
                return ModelResult("refused", usage, request_id)
        try:
            messages = [item for item in body["output"] if item["type"] != "reasoning"]
            (message,) = messages
            if status != "completed" or message["type"] != "message":
                raise ValueError("Unexpected response status or output")
            (content,) = message["content"]
            if content["type"] == "refusal":
                return ModelResult("refused", usage, request_id)
            if content["type"] != "output_text":
                raise ValueError("Unexpected response content")
            draft = request.parse_draft(content["text"])
        except (KeyError, TypeError, ValueError):
            return ModelResult("malformed", usage, request_id, 1)
        return ModelResult("succeeded", usage, request_id, draft=draft)
