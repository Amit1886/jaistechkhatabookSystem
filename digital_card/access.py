"""Access checks for cards managed through ERP linked records."""
from django.db.models import Q


def can_manage_card(user, card):
    if user.is_staff or user.is_superuser or card.profile.owner_id == user.id:
        return True
    entity = card.profile.content_object
    if not entity:
        return False
    if getattr(entity, "owner_id", None) == user.id or getattr(entity, "user_id", None) == user.id:
        return True
    if entity.__class__.__name__ == "CustomerProfile":
        manager_profile = getattr(user, "userprofile", None)
        return bool(manager_profile and getattr(manager_profile, "company_id", None) and getattr(entity, "company_id", None) == manager_profile.company_id)
    return False


def managed_cards_for(user, card_model):
    cards = card_model.objects.select_related("profile", "template").order_by("-updated_at")
    if user.is_staff or user.is_superuser:
        return list(cards)
    result = list(cards.filter(profile__owner=user))
    known = {card.pk for card in result}
    for card in cards.exclude(pk__in=known):
        if can_manage_card(user, card):
            result.append(card)
    return result

