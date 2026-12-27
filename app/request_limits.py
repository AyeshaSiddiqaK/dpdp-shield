import json
import os


class RequestSizeLimitMiddleware:
    def __init__(self, app):
        self.app = app
        try:
            self.max_bytes = int(os.getenv("MAX_REQUEST_BODY_BYTES", "16384"))
        except ValueError:
            self.max_bytes = 16384

        self.max_bytes = max(1024, min(self.max_bytes, 1_048_576))

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        body_parts = []
        total = 0

        while True:
            message = await receive()

            if message["type"] == "http.disconnect":
                return

            if message["type"] != "http.request":
                continue

            body = message.get("body", b"")
            total += len(body)

            if total > self.max_bytes:
                response = {
                    "detail": "Request body exceeds the allowed size."
                }
                encoded = json.dumps(response).encode()

                await send({
                    "type": "http.response.start",
                    "status": 413,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(encoded)).encode())
                    ]
                })
                await send({
                    "type": "http.response.body",
                    "body": encoded
                })
                return

            body_parts.append(message)

            if not message.get("more_body", False):
                break

        index = 0

        async def replay_receive():
            nonlocal index

            if index < len(body_parts):
                message = body_parts[index]
                index += 1
                return message

            return {
                "type": "http.request",
                "body": b"",
                "more_body": False
            }

        await self.app(scope, replay_receive, send)
