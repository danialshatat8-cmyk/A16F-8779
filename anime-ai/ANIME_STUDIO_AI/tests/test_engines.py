"""SIMULATED: a local fake server stands in for ComfyUI and the chat model."""
import json, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from core.engines import ChatModel, ComfyUI, EngineError, ceo_review

class Fake(BaseHTTPRequestHandler):
    seen = {}
    def log_message(self, *a): pass
    def reply(self, data, code=200):
        self.send_response(code); self.end_headers(); self.wfile.write(data)
    def do_GET(self):
        if self.path == "/history/j1":
            self.reply(json.dumps({"j1": {"outputs": {"9": {"images": [{"filename": "a.png"}]}}}}).encode())
        elif self.path.startswith("/view"): self.reply(b"PNG")
        else: self.reply(b"{}")
    def do_POST(self):
        Fake.seen = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/prompt": self.reply(b'{"prompt_id": "j1"}')
        elif self.path.startswith("/bad"): self.reply(b"{}", 500)
        else: self.reply(json.dumps({"choices": [{"message": {"content": "ok"}}]}).encode())

class EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_port}"
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close()

    def test_comfyui_flow(self):
        with tempfile.TemporaryDirectory() as tmp:
            files = ComfyUI(self.url).generate({"1": {"text": "{prompt}", "w": "{width}"}}, Path(tmp), "بحر")
            self.assertEqual(files[0].read_bytes(), b"PNG")
        self.assertEqual(Fake.seen["prompt"]["1"], {"text": "بحر", "w": 1024})

    def test_chat_and_errors(self):
        self.assertEqual(ceo_review(ChatModel(self.url, "m"), "r"), "ok")
        with self.assertRaises(EngineError):
            ChatModel(self.url + "/bad", "m").ask("a", "b")
        with self.assertRaises(EngineError):
            ChatModel("http://example.com", "m", "secret")
