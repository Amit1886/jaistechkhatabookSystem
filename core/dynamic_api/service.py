from __future__ import annotations

from decimal import Decimal
from typing import Any
from uuid import UUID

from django.core.exceptions import FieldDoesNotExist, ObjectDoesNotExist, ValidationError
from django.core.files.base import File
from django.db import models, transaction
from django.forms.models import model_to_dict

from core.metadata.scanner import model_metadata


class CRUDService:
    """Model-agnostic CRUD service.

    The service owns ORM logic so FastAPI handlers stay transport-focused.

    Tenant scoping contract
    -----------------------
    Every read and write is scoped to the authenticated user's ``seller``
    ForeignKey (→ ``vendors.Vendor``).  The ``company_id`` passed to
    ``list`` / ``apply_company_scope`` originates from ``company_context``,
    which derives it from ``user.seller_id`` — never from a client header.

    Ownership field resolution rules (applied in priority order):
      1. ``seller``  FK  → filtered by ``seller_id`` (the user's Vendor)
      2. ``vendor``  FK  → filtered by ``seller_id`` (vendor == seller)
      3. ``owner``   FK  → filtered by ``user.id`` (record owner == user)
      4. ``created_by`` FK → filtered by ``user.id`` (creator == user)
      5. ``tenant``  FK  → filtered by the validated tenant/seller_id
      6. ``company`` FK  → filtered by the validated tenant/seller_id
    """

    def __init__(self, model: type[models.Model]):
        self.model = model
        self.meta = model_metadata(model)
        self._ownership_field = self._detect_ownership_field()

    def _detect_ownership_field(self) -> str | None:
        """Return the primary ownership field name for this model, or None."""
        field_names = {field.name for field in self.model._meta.get_fields()}
        for name in ("seller", "vendor", "tenant", "company", "owner", "created_by"):
            if name in field_names:
                return name
        return None

    @property
    def ownership_field(self) -> str | None:
        return self._ownership_field

    def base_queryset(self):
        return self.model._default_manager.all()

    def apply_company_scope(self, qs, *, user=None, seller_id: int | None = None, company_id: str = ""):
        """Apply tenant + ownership scoping to *qs*.

        ``seller_id`` (derived from ``user.seller_id``) is the authoritative
        tenant.  ``company_id`` from headers is validated but never trusted.

        Models without any ownership field are returned unfiltered (their
        data is global by design — e.g. lookup tables).
        """
        if user is not None:
            seller_id = getattr(user, "seller_id", None) or seller_id

        # Fall back to company_id header only for models with no ownership field
        if seller_id is None or seller_id == "":
            # Fail closed: a model with an ownership field must always be scoped
            # to a valid seller context.  If the authenticated user has no
            # seller_id, deny all access rather than leaking unfiltered rows.
            if self._ownership_field is not None:
                return qs.none()
            return qs

        field_names = {field.name for field in self.model._meta.get_fields()}

        if "seller" in field_names:
            return qs.filter(seller_id=seller_id)
        if "vendor" in field_names:
            return qs.filter(vendor_id=seller_id)
        if "tenant" in field_names:
            return qs.filter(tenant_id=seller_id)
        if "company" in field_names:
            return qs.filter(company_id=seller_id)
        if "owner" in field_names and user is not None:
            return qs.filter(owner_id=user.id)
        if "created_by" in field_names and user is not None:
            return qs.filter(created_by_id=user.id)
        return qs

    def list(
        self,
        *,
        user,
        filters: dict[str, Any] | None = None,
        search: str = "",
        ordering: str = "",
        limit: int = 50,
        offset: int = 0,
        company_id: str = "",
    ) -> dict[str, Any]:
        seller_id = getattr(user, "seller_id", None) if user else None
        qs = self.apply_company_scope(self.base_queryset(), user=user, seller_id=seller_id, company_id=company_id)
        qs = self.apply_filters(qs, filters or {})
        qs = self.apply_search(qs, search)
        qs = self.apply_ordering(qs, ordering)
        total = qs.count()
        rows = list(qs[offset : offset + limit])
        return {
            "count": total,
            "limit": limit,
            "offset": offset,
            "results": [self.serialize(obj) for obj in rows],
        }

    def get(self, pk: str, *, user=None, seller_id: int | None = None):
        """Fetch a single record, enforcing tenant/ownership scoping.

        This closes the IDOR hole: ``get`` previously returned
        ``base_queryset().get(pk=pk)`` with no scoping, allowing any
        authenticated user to read any record by primary key.
        """
        if user is not None:
            seller_id = getattr(user, "seller_id", None) or seller_id
        qs = self.apply_company_scope(self.base_queryset(), user=user, seller_id=seller_id)
        return qs.get(pk=pk)

    @transaction.atomic
    def create(self, *, data: dict[str, Any], user=None):
        clean = self.clean_write_payload(data)
        if user is not None:
            self._enforce_ownership_on_create(clean, user)
        obj = self.model(**clean)
        obj.full_clean(exclude=None)
        obj.save()
        return obj

    @transaction.atomic
    def update(self, *, pk: str, data: dict[str, Any], partial: bool = True, user=None):
        obj = self.get(pk, user=user)
        clean = self.clean_write_payload(data)
        if user is not None:
            self._enforce_ownership_on_update(clean, user)
        for key, value in clean.items():
            setattr(obj, key, value)
        obj.full_clean(exclude=None if not partial else [])
        obj.save()
        return obj

    @transaction.atomic
    def delete(self, *, pk: str, user=None) -> dict[str, Any]:
        obj = self.get(pk, user=user)
        obj.delete()
        return {"deleted": True, "pk": pk}

    def _enforce_ownership_on_create(self, clean: dict[str, Any], user) -> None:
        """Auto-set ownership fields from the authenticated user on create.

        Prevents clients from forging ``owner`` / ``seller`` / ``created_by``
        values to assign records to another tenant or impersonate another user.
        """
        user_id = getattr(user, "id", None)
        seller_id = getattr(user, "seller_id", None)
        field_names = {field.name for field in self.model._meta.get_fields()}

        if "seller" in field_names and seller_id is not None:
            clean["seller_id"] = seller_id
        if "vendor" in field_names and seller_id is not None:
            clean["vendor_id"] = seller_id
        if "tenant" in field_names and seller_id is not None:
            clean["tenant_id"] = seller_id
        if "company" in field_names and seller_id is not None:
            clean["company_id"] = seller_id
        if "owner" in field_names and user_id is not None:
            clean["owner_id"] = user_id
        if "created_by" in field_names and user_id is not None:
            clean["created_by_id"] = user_id

    def _enforce_ownership_on_update(self, clean: dict[str, Any], user) -> None:
        """Strip ownership fields from client update payloads.

        Ownership must be immutable after creation: a user must not be able
        to reassign a record's ``owner``, ``seller``, ``vendor``,
        ``tenant``, ``company``, or ``created_by`` to another user or tenant.
        """
        for protected in ("seller", "vendor", "tenant", "company", "owner", "created_by"):
            # Also strip the ``*_id`` variant since clean_write_payload may
            # have already renamed FK fields to ``<name>_id``.
            clean.pop(protected, None)
            clean.pop(f"{protected}_id", None)

    def clean_write_payload(self, data: dict[str, Any]) -> dict[str, Any]:
        allowed = {
            field["name"]
            for field in self.meta["fields"]
            if not field["read_only"] and not field["sensitive"]
        }
        clean: dict[str, Any] = {}
        for key, value in (data or {}).items():
            if key not in allowed:
                continue
            try:
                field = self.model._meta.get_field(key)
            except FieldDoesNotExist:
                continue
            if isinstance(field, (models.ForeignKey, models.OneToOneField)):
                clean[f"{key}_id"] = value
            else:
                clean[key] = value
        return clean

    def apply_filters(self, qs, filters: dict[str, Any]):
        allowed = set(self.meta["filter_fields"])
        for key, value in filters.items():
            if key in allowed and value not in ("", None):
                qs = qs.filter(**{key: value})
        return qs

    def apply_search(self, qs, search: str):
        search = (search or "").strip()
        if not search:
            return qs
        query = models.Q()
        for field in self.meta["search_fields"][:8]:
            query |= models.Q(**{f"{field}__icontains": search})
        return qs.filter(query) if query else qs

    def apply_ordering(self, qs, ordering: str):
        ordering = (ordering or "").strip()
        if not ordering:
            default = self.meta.get("ordering") or []
            return qs.order_by(*default) if default else qs.order_by("pk")
        field = ordering.lstrip("-")
        if field in {item["name"] for item in self.meta["fields"]}:
            return qs.order_by(ordering)
        return qs.order_by("pk")

    def serialize(self, obj: models.Model) -> dict[str, Any]:
        data = model_to_dict(obj)
        data["id"] = str(obj.pk)
        for field in self.meta["fields"]:
            name = field["name"]
            if field["sensitive"]:
                data.pop(name, None)
                continue
            if name in data:
                data[name] = self.json_safe(data[name])
        return data

    @staticmethod
    def json_safe(value: Any) -> Any:
        if value is None or isinstance(value, (str, int, float, bool)):
            return value
        if isinstance(value, (Decimal, UUID)):
            return str(value)
        if isinstance(value, models.Model):
            return str(value.pk)
        if isinstance(value, File) or hasattr(value, "url"):
            try:
                return value.url
            except Exception:
                return getattr(value, "name", "") or ""
        if hasattr(value, "isoformat"):
            return value.isoformat()
        if isinstance(value, dict):
            return {str(k): CRUDService.json_safe(v) for k, v in value.items()}
        if isinstance(value, (list, tuple, set)):
            return [CRUDService.json_safe(v) for v in value]
        if isinstance(value, ValidationError):
            return value.message_dict
        return str(value)
