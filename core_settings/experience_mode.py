from typing import Dict

EXPERIENCE_MODES = ("BEGINNER", "ADVANCED", "SUPER_ADVANCED")

MODE_CONFIGS: Dict[str, Dict[str, object]] = {
    "BEGINNER": {
        "label": "Beginner (Guided)",
        "show_guided_help": True,
        "show_advanced_filters": False,
        "show_power_audit_tools": False,
        "show_keyboard_shortcuts": False,
    },
    "ADVANCED": {
        "label": "Advanced (Pro)",
        "show_guided_help": False,
        "show_advanced_filters": True,
        "show_power_audit_tools": False,
        "show_keyboard_shortcuts": True,
    },
    "SUPER_ADVANCED": {
        "label": "Super Advanced (Power)",
        "show_guided_help": False,
        "show_advanced_filters": True,
        "show_power_audit_tools": True,
        "show_keyboard_shortcuts": True,
    },
}


def get_user_experience_mode(request) -> str:
    mode = (request.session.get("experience_mode") or "BEGINNER").upper()
    return mode if mode in EXPERIENCE_MODES else "BEGINNER"


def set_user_experience_mode(request, mode: str) -> str:
    normalized = (mode or "BEGINNER").strip().upper()
    if normalized not in EXPERIENCE_MODES:
        normalized = "BEGINNER"
    request.session["experience_mode"] = normalized
    request.session.modified = True
    if hasattr(request.session, "save"):
        request.session.save()
    return normalized


def get_experience_mode_config(mode: str) -> Dict[str, object]:
    return MODE_CONFIGS.get((mode or "BEGINNER").upper(), MODE_CONFIGS["BEGINNER"])


def experience_mode_context(request) -> Dict[str, object]:
    mode = get_user_experience_mode(request)
    return {
        "experience_mode": mode,
        "experience_mode_config": get_experience_mode_config(mode),
    }
