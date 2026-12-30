"""
WebSocket routing for Company Communication.
"""
from django.urls import re_path
from . import communication_consumer

websocket_urlpatterns = [
    re_path(r"^ws/company/communication/(?P<channel_id>[0-9a-f-]+)/$", communication_consumer.CompanyCommunicationConsumer.as_asgi()),
]

