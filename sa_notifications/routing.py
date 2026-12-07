from django.urls import re_path

from sa_notifications.consumers import SANotificationConsumer

websocket_urlpatterns = [
    re_path(r'^ws/sa/notifications/$', SANotificationConsumer.as_asgi()),
]
