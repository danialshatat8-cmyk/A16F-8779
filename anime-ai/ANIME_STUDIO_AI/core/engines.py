"""Pluggable AI engines: ComfyUI images and an OpenAI-compatible chat model."""
from __future__ import annotations
import json, time, urllib.parse, urllib.request
from pathlib import Path

class EngineError(RuntimeError):
    pass

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None  # never forward an API key to another address

def _http(url: str, body=None, headers=None, timeout=60) -> bytes:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data, {"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.build_opener(_NoRedirect).open(request, timeout=timeout) as response:
            return response.read()
    except (OSError, ValueError) as exc:
        raise EngineError(f"تعذّر الاتصال بالمحرك: {exc}") from exc

def _fill(node, values: dict):
    if isinstance(node, dict):
        return {k: _fill(v, values) for k, v in node.items()}
    if isinstance(node, list):
        return [_fill(v, values) for v in node]
    return values.get(node, node) if isinstance(node, str) else node

class ComfyUI:
    """workflow: exported in API format, with "{prompt}", "{seed}", "{width}", "{height}"."""
    def __init__(self, url: str = "http://127.0.0.1:8188"):
        self.url = url.rstrip("/")

    def available(self) -> bool:
        try:
            json.loads(_http(self.url + "/system_stats", timeout=5))
            return True
        except (EngineError, ValueError):
            return False

    def generate(self, workflow: dict, folder: Path, prompt: str, seed: int = 0,
                 width: int = 1024, height: int = 576, timeout: float = 600) -> list[Path]:
        filled = _fill(workflow, {"{prompt}": prompt, "{seed}": seed,
                                  "{width}": width, "{height}": height})
        job = json.loads(_http(self.url + "/prompt", {"prompt": filled})).get("prompt_id")
        if not job:
            raise EngineError("ComfyUI رفض سير العمل.")
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            entry = json.loads(_http(f"{self.url}/history/{job}")).get(job)
            if entry:
                if entry.get("status", {}).get("status_str") == "error":
                    raise EngineError("فشل التوليد داخل ComfyUI.")
                files = []
                for output in entry.get("outputs", {}).values():
                    for image in output.get("images", []):
                        query = urllib.parse.urlencode({k: image.get(k, "") for k in ("filename", "subfolder", "type")})
                        folder.mkdir(parents=True, exist_ok=True)
                        target = folder / f"{job}_{Path(image['filename']).name}"
                        target.write_bytes(_http(f"{self.url}/view?{query}"))
                        files.append(target)
                if not files:
                    raise EngineError("لم ينتج سير العمل أي صورة.")
                return files
            time.sleep(1)
        raise EngineError("انتهت مهلة ComfyUI.")

class ChatModel:
    """Any OpenAI-compatible /chat/completions endpoint. The key stays in memory."""
    def __init__(self, base_url: str, model: str, key: str = ""):
        parts = urllib.parse.urlparse(base_url)
        if parts.scheme != "https" and parts.hostname not in ("127.0.0.1", "localhost"):
            raise EngineError("استخدم https (أو خادماً محلياً).")
        if not model.strip():
            raise EngineError("اكتب اسم النموذج.")
        self.url, self.model, self.key = base_url.rstrip("/") + "/chat/completions", model.strip(), key

    def ask(self, system: str, user: str) -> str:
        headers = {"Authorization": f"Bearer {self.key}"} if self.key else {}
        raw = _http(self.url, {"model": self.model, "messages": [
            {"role": "system", "content": system}, {"role": "user", "content": user}]}, headers, 120)
        try:
            return json.loads(raw)["choices"][0]["message"]["content"].strip()
        except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
            raise EngineError("رد غير مفهوم من النموذج.") from exc

def ceo_review(model: ChatModel, report: str) -> str:
    """Advice only: the model gets no tools, so it cannot hire, spend, delete or publish."""
    return model.ask("أنت مدير تنفيذي لاستوديو أنمي. حلل التقرير: التأخير والاختناقات ثم خطوات مقترحة. "
                     "لا تخترع أرقاماً غير موجودة.", report)
