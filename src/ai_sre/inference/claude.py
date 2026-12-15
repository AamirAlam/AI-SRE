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


class Claude:
    adapter: Literal["claude-v1"] = "claude-v1"

    def __init__(self, client: httpx.AsyncClient, model: str, price: Price):
        self.client = client
        self.model = model
        self.price = price

    async def complete(self, request: ModelRequest) -> ModelResult:
        try:
            response = await self.client.post(
                "https://api.anthropic.com/v1/messages",
                json={
                    "model": self.model,
                    "max_tokens": MAX_OUTPUT_TOKENS,
                    "system": request.instructions,
                    "messages": [{"role": "user", "content": request.evidence}],
                    "output_config": {
                        "format": {
                            "type": "json_schema",
                            "schema": request.response_type.model_json_schema(),
                        },
                    },
                },
            )
        except httpx.TimeoutException:
            return ModelResult("timeout")
        except httpx.RequestError:
            return ModelResult("provider_unavailable")

        value = response.headers.get("request-id", "")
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
            if not isinstance(body, dict) or body.get("model") != self.model:
                return ModelResult("usage_unknown", request_id=request_id)
            usage = Usage.model_validate(body.get("usage"))
        except ValueError:
            return ModelResult("usage_unknown", request_id=request_id)
        stop = body.get("stop_reason")
        if stop == "refusal":
            return ModelResult("refused", usage, request_id)
        if stop == "max_tokens":
            return ModelResult("truncated", usage, request_id, 1)
        try:
            content = body["content"]
            if stop != "end_turn" or len(content) != 1 or content[0]["type"] != "text":
                return ModelResult("malformed", usage, request_id, 1)
            draft = request.parse_draft(content[0]["text"])
        except (KeyError, IndexError, TypeError, ValueError):
            return ModelResult("malformed", usage, request_id, 1)
        return ModelResult("succeeded", usage, request_id, draft=draft)
