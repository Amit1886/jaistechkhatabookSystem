try:
    from channels.generic.websocket import AsyncJsonWebsocketConsumer
    from channels.db import database_sync_to_async
except Exception:
    AsyncJsonWebsocketConsumer = object
    database_sync_to_async = None


def _verified_tenant_id_for_user(user_id, requested_tenant_id):
    """Resolve a websocket tenant only from an active membership.

    A query string may select between a user's memberships, but can never
    grant access to an arbitrary tenant.  With multiple memberships, the
    client must make an explicit, verified selection.
    """
    from apps.platform.identity.models import TenantMembership

    memberships = TenantMembership.objects.filter(
        user_id=user_id,
        is_active=True,
        tenant__status="active",
    )
    if requested_tenant_id:
        membership = memberships.filter(tenant_id=requested_tenant_id).first()
        return str(membership.tenant_id) if membership else None
    if memberships.count() != 1:
        return None
    return str(memberships.values_list("tenant_id", flat=True).first())


class WorkforceConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        user = self.scope.get("user")
        if not getattr(user, "is_authenticated", False) or database_sync_to_async is None:
            await self.close()
            return

        raw_query = (self.scope.get("query_string") or b"").decode("utf-8", errors="ignore")
        requested_tenant_id = ""
        for pair in raw_query.split("&"):
            key, _, value = pair.partition("=")
            if key == "tenant":
                requested_tenant_id = value
                break
        tenant_id = await database_sync_to_async(_verified_tenant_id_for_user)(
            user.pk, requested_tenant_id
        )
        if tenant_id is None:
            await self.close()
            return

        self.tenant_id = tenant_id
        self.group_name = f"workforce_events_{tenant_id}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "channel_layer") and getattr(self, "group_name", None):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def workforce_event(self, event):
        event_tenant_id = str(event.get("tenant_id") or "")
        if event_tenant_id and event_tenant_id != getattr(self, "tenant_id", None):
            return
        await self.send_json(event.get("payload", {}))

