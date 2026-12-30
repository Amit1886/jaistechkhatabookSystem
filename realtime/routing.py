from django.urls import re_path

from .consumers import StreamConsumer, TenantERPEventConsumer

websocket_urlpatterns = [
    re_path(r"ws/realtime/(?P<stream_name>[a-z_]+)/$", StreamConsumer.as_asgi()),
    re_path(r"ws/erp/live/$", TenantERPEventConsumer.as_asgi()),
]
