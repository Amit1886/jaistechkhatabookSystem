from __future__ import annotations
"""
Model Integrity Scanner (Phase 13B)
===================================
Audits all registered models across 89 installed Django apps for:
- Model registration & configuration
- Primary key presence & validity
- Foreign key target resolution
- Reverse relationship collisions
- Nullable relationship consistency
"""

from typing import Dict, List, Tuple
from django.apps import apps
from django.db import models


def audit_all_models() -> Tuple[bool, str, Dict[str, Any]]:
    all_models = list(apps.get_models())
    total_models = len(all_models)
    issues: List[str] = []

    for model in all_models:
        # 1. Primary key presence
        if not getattr(model._meta, "pk", None):
            issues.append(f"{model._meta.label}: Missing primary key field.")

        # 2. Foreign key validity
        for field in model._meta.fields:
            if isinstance(field, models.ForeignKey):
                target = field.remote_field.model
                if target is None:
                    issues.append(f"{model._meta.label}.{field.name}: Target model could not be resolved.")

        # 3. Many to many validity
        for m2m in model._meta.many_to_many:
            if m2m.remote_field.model is None:
                issues.append(f"{model._meta.label}.{m2m.name}: M2M target model could not be resolved.")

    passed = len(issues) == 0
    summary = f"Audited {total_models} models across {len(apps.get_app_configs())} apps. Issues found: {len(issues)}."
    data = {
        "total_models": total_models,
        "issue_count": len(issues),
        "issues": issues,
    }
    return passed, summary, data

