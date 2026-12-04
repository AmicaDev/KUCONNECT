import json
from channels.generic.websocket import AsyncWebsocketConsumer


class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.thread_id = self.scope["url_route"]["kwargs"].get("thread_id")
        self.room_group_name = f"chat_{self.thread_id}"

        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            # Reject unauthenticated connections in production
            await self.close(code=4001)
            return

        await self.channel_layer.group_add(self.room_group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "room_group_name"):
            await self.channel_layer.group_discard(self.room_group_name, self.channel_name)

    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
        except Exception:
            return

        action = data.get("action")
        user = self.scope.get("user")

        if action == "typing":
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    "type": "typing_indicator",
                    "username": user.username if user else "peer",
                    "display_name": user.display_name if user else "Classmate",
                    "is_typing": data.get("is_typing", True),
                },
            )
        elif action == "message":
            body = data.get("body", "").strip()
            if body:
                await self.channel_layer.group_send(
                    self.room_group_name,
                    {
                        "type": "chat_message",
                        "sender_username": user.username if user else "peer",
                        "sender_name": user.display_name if user else "Classmate",
                        "body": body,
                        "created_at": data.get("created_at"),
                    },
                )

    async def chat_message(self, event):
        await self.send(
            text_data=json.dumps(
                {
                    "type": "message",
                    "sender_username": event["sender_username"],
                    "sender_name": event["sender_name"],
                    "body": event["body"],
                    "created_at": event.get("created_at"),
                }
            )
        )

    async def typing_indicator(self, event):
        await self.send(
            text_data=json.dumps(
                {
                    "type": "typing",
                    "username": event["username"],
                    "display_name": event["display_name"],
                    "is_typing": event["is_typing"],
                }
            )
        )
