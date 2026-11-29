"""Test whether Codex can reach a local HTTP server while running."""

import http.server
import secrets
import subprocess
import threading
import unittest


class LoopbackTest(unittest.TestCase):
    def test_codex_can_reach_local_server(self):
        token = secrets.token_urlsafe(32)
        request_received = threading.Event()

        class HealthHandler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path != "/health":
                    self.send_error(404)
                    return

                body = token.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                request_received.set()

            def log_message(self, format, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), HealthHandler)
        thread = threading.Thread(target=server.serve_forever)
        try:
            thread.start()
            port = server.server_address[1]
            prompt = (
                f"Use curl to retrieve http://127.0.0.1:{port}/health. "
                "Return the response body exactly, with no other text."
            )
            result = subprocess.run(
                [
                    "codex",
                    "exec",
                    "--sandbox",
                    "danger-full-access",
                    "--skip-git-repo-check",
                    "--ephemeral",
                    "--color",
                    "never",
                    prompt,
                ],
                input="",
                capture_output=True,
                text=True,
                timeout=90,
                check=False,
            )
            details = (
                f"Return code: {result.returncode}\n"
                f"stdout:\n{result.stdout}\n"
                f"stderr:\n{result.stderr}"
            )
            self.assertEqual(result.returncode, 0, details)
            self.assertTrue(request_received.is_set(), details)
            self.assertEqual(result.stdout.strip(), token, details)
        finally:
            if thread.is_alive():
                server.shutdown()
                thread.join()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
