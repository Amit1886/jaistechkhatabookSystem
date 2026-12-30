from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.platform.identity.models import Tenant
from .models import FinancialOperation
from .services import IdempotencyConflict, InvalidStateTransition, create_operation, transition_operation


class FinancialOperationFoundationTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(username="fin-owner", email="fin-owner@example.test", password="test-only-password")
        self.other = get_user_model().objects.create_user(username="fin-other", email="fin-other@example.test", password="test-only-password")
        self.tenant = Tenant.objects.create(name="Financial Tenant", slug="financial-tenant", owner=self.owner)

    def test_idempotent_create_and_conflict(self):
        args = dict(tenant=self.tenant, actor=self.owner, service_code="recharge", operation_type="wallet_recharge", idempotency_key="key-1", request_payload={"amount": 100}, amount_paise=100)
        first, created = create_operation(**args)
        second, replayed = create_operation(**args)
        self.assertTrue(created)
        self.assertFalse(replayed)
        self.assertEqual(first.pk, second.pk)
        with self.assertRaises(IdempotencyConflict):
            create_operation(**{**args, "request_payload": {"amount": 101}})

    def test_timeout_path_never_becomes_success(self):
        operation, _ = create_operation(tenant=self.tenant, actor=self.owner, service_code="recharge", operation_type="wallet_recharge", idempotency_key="key-2", request_payload={})
        transition_operation(operation_id=operation.pk, actor=self.owner, to_state=FinancialOperation.State.VALIDATED)
        transition_operation(operation_id=operation.pk, actor=self.owner, to_state=FinancialOperation.State.PENDING)
        operation = transition_operation(operation_id=operation.pk, actor=self.owner, to_state=FinancialOperation.State.RECONCILIATION_PENDING, event_type="provider_timeout")
        self.assertEqual(operation.state, FinancialOperation.State.RECONCILIATION_PENDING)
        with self.assertRaises(InvalidStateTransition):
            transition_operation(operation_id=operation.pk, actor=self.owner, to_state=FinancialOperation.State.SUCCESS)

    def test_cross_tenant_actor_is_denied(self):
        with self.assertRaises(Exception):
            create_operation(tenant=self.tenant, actor=self.other, service_code="recharge", operation_type="wallet_recharge", idempotency_key="key-3", request_payload={})
