import json
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.settings import api_settings as jwt_api_settings
from rest_framework_simplejwt.tokens import AccessToken


@database_sync_to_async
def _get_user_from_jwt(token_str):
    if not token_str:
        return None
    try:
        access = AccessToken(token_str)
        user_id = access.get(jwt_api_settings.USER_ID_CLAIM)
        if not user_id:
            return None
        User = get_user_model()
        return User.objects.filter(pk=user_id, is_active=True).first()
    except (InvalidToken, TokenError, Exception):
        return None


class SANotificationConsumer(AsyncWebsocketConsumer):
    """WebSocket consumer for per-user superadmin notification bell and approval updates."""

    group_name = None

    async def _resolve_user(self):
        query_string = self.scope.get('query_string', b'').decode('utf-8', errors='ignore')
        params = parse_qs(query_string)
        token_list = params.get('token') or []
        if token_list:
            user = await _get_user_from_jwt(token_list[0].strip())
            if user is not None:
                return user

        session_user = self.scope.get('user')
        if session_user is not None and getattr(session_user, 'is_authenticated', False):
            return session_user
        return None

    async def connect(self):
        user = await self._resolve_user()
        if user is None:
            await self.close(code=4001)
            return

        self.user = user
        cfg = getattr(settings, 'SA_NOTIFICATIONS', {}) or {}
        prefix = cfg.get('CHANNEL_GROUP_PREFIX', 'sa_user_')
        self.group_name = f"{prefix}{user.pk}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if self.group_name and self.channel_layer:
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        if not text_data:
            return
        raw = text_data.strip()
        if raw.lower() == 'ping':
            await self.send(text_data=json.dumps({'type': 'pong'}))
            return
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return
        if isinstance(data, dict) and data.get('type') == 'ping':
            await self.send(text_data=json.dumps({'type': 'pong'}))

    async def sa_notification(self, event):
        await self.send(
            text_data=json.dumps(
                {
                    'type': 'notification',
                    'data': event.get('payload', {}),
                }
            )
        )
