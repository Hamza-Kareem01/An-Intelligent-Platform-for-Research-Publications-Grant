import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model
from .models import Message, ResearchPaper

User = get_user_model()

class MessageConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.user = self.scope['user']
        if self.user.is_anonymous:
            await self.close()
            return

        self.paper_id = self.scope['url_route']['kwargs']['pk']
        self.room_group_name = f'chat_paper_{self.paper_id}'

        # Join room group
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )
        await self.accept()

    async def disconnect(self, close_code):
        # Leave room group
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )

    # Receive message from WebSocket
    async def receive(self, text_data):
        data = json.loads(text_data)
        message = data.get('message')
        receiver_id = data.get('receiver_id')

        if not message or not receiver_id:
            return

        saved_msg = await self.save_message(self.user.id, receiver_id, self.paper_id, message)
        if saved_msg:
            # Send message to room group
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'chat_message',
                    'message': message,
                    'sender_id': self.user.id,
                    'sender_name': self.user.username,
                    'sender_role': self.user.role,
                    'receiver_id': receiver_id,
                    'timestamp': saved_msg.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
                }
            )

    # Receive message from room group
    async def chat_message(self, event):
        # Send message to WebSocket
        await self.send(text_data=json.dumps({
            'message': event['message'],
            'sender_id': event['sender_id'],
            'sender_name': event['sender_name'],
            'sender_role': event['sender_role'],
            'receiver_id': event['receiver_id'],
            'timestamp': event['timestamp'],
        }))

    @database_sync_to_async
    def save_message(self, sender_id, receiver_id, paper_id, message):
        try:
            sender = User.objects.get(id=sender_id)
            receiver = User.objects.get(id=receiver_id)
            paper = ResearchPaper.objects.get(id=paper_id)
            msg = Message.objects.create(sender=sender, receiver=receiver, research_paper=paper, message=message)
            
            # Send Notification to receiver
            from .models import Notification
            unread_count = Message.objects.filter(sender=sender, receiver=receiver, research_paper=paper, is_read=False).count()
            if unread_count == 1:
                Notification.objects.create(
                    user=receiver,
                    title=f"New Message from {sender.get_role_display()}",
                    message=f"{sender.username} sent you a message regarding '{paper.title}'.",
                    notification_type='general',
                    link=f"/research/campaign/{paper.id}/chat/{sender.role}/"
                )
            return msg
        except Exception as e:
            print(f"Websocket save_message error: {e}")
            return None
