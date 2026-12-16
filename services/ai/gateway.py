import json
import httpx

class LocalAI:
    def __init__(self, base_url, model, timeout=120, api_key=None):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.headers = {"Authorization": "Bearer " + api_key} if api_key else {}

    def available(self):
        try:
            with httpx.Client(timeout=3, trust_env=False, headers=self.headers) as client:
                response = client.get(self.base_url + "/models")
                response.raise_for_status()
                return any(item.get("id") == self.model for item in response.json().get("data", []))
        except (httpx.HTTPError, ValueError, AttributeError, TypeError):
            return False

    def complete(self, messages, max_tokens=1024):
        if not 1 <= max_tokens <= 2048:
            raise ValueError("Invalid token limit")
        with httpx.Client(timeout=self.timeout, trust_env=False, headers=self.headers) as client:
            response = client.post(self.base_url + "/chat/completions", json={
                "model": self.model, "messages": messages, "max_tokens": max_tokens,
                "stream": False,
            })
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]

    def stream(self, messages, max_tokens=1024):
        if not 1 <= max_tokens <= 2048:
            raise ValueError("Invalid token limit")
        with httpx.Client(timeout=self.timeout, trust_env=False, headers=self.headers) as client:
            with client.stream("POST", self.base_url + "/chat/completions", json={
                "model": self.model, "messages": messages, "max_tokens": max_tokens,
                "stream": True,
            }) as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    if not line.startswith("data:"):
                        continue
                    payload = line[5:].strip()
                    if payload == "[DONE]":
                        return
                    data = json.loads(payload)
                    if data.get("error"):
                        raise ValueError("AI stream error")
                    choices = data.get("choices") or []
                    if choices:
                        token = choices[0].get("delta", {}).get("content")
                        if isinstance(token, str) and token:
                            yield token
