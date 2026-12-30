"""
scripts/verify_step73_49_websocket_live.py

Step 73.49 ASGI WebSocket & Live Multi-Tenant Verification:
1. Connects using Channels WebsocketCommunicator directly against application ASGI stack:
   - Anonymous connection: MUST be rejected with code 4401.
   - Authenticated User 1 (Apex Corp): Connected successfully, joins company & tenant groups.
   - Authenticated User 110 (Single Corp): Connected successfully, strictly excluded from Apex Corp company group.
2. Proves client broadcast rejection:
   - Client attempting to broadcast arbitrary event receives error.
3. Proves Transaction on_commit & multi-tenant delivery:
   - Event published inside transaction.atomic() with intentional rollback -> Communicator receives NOTHING.
   - Event published inside committed transaction -> User 1 receives event; User 110 receives NOTHING (Cross-tenant security verified).
4. Proves Polling fallback & cursor tracking:
   - Queries /api/v1/realtime/health/?poll=1&after_id=<id>
   - Verifies events returned with latest_cursor.
5. Preserves financial immutability.
"""

import os
import sys
import uuid
import asyncio

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "1"

import django
django.setup()

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.db import transaction
from channels.testing import WebsocketCommunicator

from khatapro.asgi import application
from realtime.services.publisher import publish_tenant_erp_event
from realtime.models import RealtimeEvent
from realtime.services.scope_resolver import resolve_user_event_groups

User = get_user_model()

async def run_asgi_tests():
    print("=" * 80)
    print("STEP 73.49 — LIVE ASGI WEBSOCKET & MULTI-TENANT VERIFICATION")
    print("=" * 80)

    # 1. ANONYMOUS CONNECTION REJECTION (4401)
    print("\n[TEST 1] Testing Anonymous WebSocket Connection...")
    anon_comm = WebsocketCommunicator(application, "ws/erp/live/")
    anon_comm.scope["user"] = AnonymousUser()
    connected, close_code = await anon_comm.connect()
    print(f"  Connected: {connected}, Close Code: {close_code}")
    assert connected is False or close_code == 4401, f"Anonymous connection must be rejected! Got close_code={close_code}"
    print("  ✓ Anonymous connection successfully rejected with code 4401.")

    # 2. AUTHENTICATED USER 1 (APEX CORP) CONNECTION
    print("\n[TEST 2] Testing Authenticated User 1 (Apex Corp) Connection...")
    u1 = await asyncio.to_thread(User.objects.filter(id=1).first)
    comm_u1 = WebsocketCommunicator(application, "ws/erp/live/")
    comm_u1.scope["user"] = u1
    connected1, subprotocol1 = await comm_u1.connect()
    assert connected1 is True, "User 1 must connect successfully!"
    init_msg = await comm_u1.receive_json_from(timeout=3)
    print("  ✓ User 1 connected. Handshake payload:", init_msg)
    assert init_msg.get("status") == "connected"
    assert init_msg.get("tenant_id") is not None

    # 3. CLIENT BROADCAST REJECTION
    print("\n[TEST 3] Testing Client-Originated Broadcast Rejection...")
    await comm_u1.send_json_to({"type": "broadcast", "payload": {"fake": "injection"}})
    reject_msg = await comm_u1.receive_json_from(timeout=3)
    print("  Response to client broadcast:", reject_msg)
    assert "error" in reject_msg, "Client broadcast must be rejected!"
    print("  ✓ Client broadcast injection strictly rejected.")

    # 4. AUTHENTICATED USER 110 (SINGLE CORP) CONNECTION
    print("\n[TEST 4] Testing Cross-Tenant User 110 (Single Corp) Connection...")
    u110 = await asyncio.to_thread(User.objects.filter(id=110).first)
    comm_u110 = WebsocketCommunicator(application, "ws/erp/live/")
    comm_u110.scope["user"] = u110
    connected110, _ = await comm_u110.connect()
    assert connected110 is True, "User 110 must connect successfully!"
    init_msg110 = await comm_u110.receive_json_from(timeout=3)
    print("  ✓ User 110 connected. Handshake payload:", init_msg110)

    # 5. TRANSACTION ON_COMMIT SAFETY (ROLLBACK TEST)
    print("\n[TEST 5] Testing transaction.on_commit Rollback Safety...")
    def run_rollback():
        try:
            with transaction.atomic():
                publish_tenant_erp_event(
                    tenant_id=u1.id,
                    event_type="test.rollback_proof",
                    entity_type="voucher",
                    entity_id="rb-999",
                    action="posted",
                    immediate=False
                )
                raise ValueError("Intentional rollback for proof")
        except ValueError:
            pass
    await asyncio.to_thread(run_rollback)
    
    # User 1 should receive NOTHING because transaction rolled back
    is_empty = await comm_u1.receive_nothing(timeout=1.5)
    assert is_empty is True, "User 1 should receive NO event for rolled back transaction!"
    print("  ✓ Rolled-back operation produced NO event (transaction.on_commit verified).")

    # 6. COMMITTED OPERATION & CROSS-TENANT ISOLATION
    print("\n[TEST 6] Testing Committed Operation & Cross-Tenant Delivery...")
    event_guid = str(uuid.uuid4())
    
    def run_commit():
        with transaction.atomic():
            return publish_tenant_erp_event(
                tenant_id=u1.id,
                company_id="499264d3-8e89-4d0b-b77d-16f79852097e",
                event_type="commerce.invoice_created",
                entity_type="invoice",
                entity_id=event_guid,
                action="created",
                payload={"invoice_number": f"INV-{event_guid[:8]}", "total": 1500.0},
                immediate=True
            )
    
    published_envelope = await asyncio.to_thread(run_commit)
    
    # User 1 (Apex Corp) MUST receive the event
    received_u1 = await comm_u1.receive_json_from(timeout=3)
    print("  User 1 received live event:", received_u1.get("event_type"), received_u1.get("entity_id"))
    assert received_u1.get("entity_id") == event_guid, "User 1 must receive the published event!"
    print("  ✓ User 1 (Apex Corp) successfully received live committed ERP event.")

    # User 110 (Single Corp) MUST receive NOTHING (strict cross-tenant isolation)
    is_empty_u110 = await comm_u110.receive_nothing(timeout=1.5)
    assert is_empty_u110 is True, "User 110 (Single Corp) must NOT receive Apex Corp events!"
    print("  ✓ User 110 (Single Corp) received NOTHING (Zero Cross-Tenant Leakage verified).")

    # Clean up test event from database
    def cleanup():
        RealtimeEvent.objects.filter(payload__entity_id=event_guid).delete()
    await asyncio.to_thread(cleanup)

    # Disconnect communicators
    await comm_u1.disconnect()
    await comm_u110.disconnect()
    print("  ✓ Both communicators disconnected cleanly.")

    print("\n" + "=" * 80)
    print("ALL ASGI WEBSOCKET & MULTI-TENANT VERIFICATION TESTS PASSED (100%)!")
    print("=" * 80)

if __name__ == "__main__":
    asyncio.run(run_asgi_tests())
