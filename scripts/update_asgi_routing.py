with open("khatapro/asgi.py", "r", encoding="utf-8") as f:
    text = f.read()

target = "import enterprise_control.routing  # noqa: E402"
if target in text and "communication_routing" not in text:
    replacement = target + "\nimport core_settings.communication_routing  # noqa: E402"
    text = text.replace(target, replacement, 1)

target2 = "+ enterprise_control.routing.websocket_urlpatterns"
if target2 in text and "communication_routing" not in text:
    replacement2 = target2 + "\n    + core_settings.communication_routing.websocket_urlpatterns"
    text = text.replace(target2, replacement2, 1)

with open("khatapro/asgi.py", "w", encoding="utf-8") as f:
    f.write(text)
print("Updated khatapro/asgi.py with communication_routing")

