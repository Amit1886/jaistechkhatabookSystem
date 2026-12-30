from django.test import SimpleTestCase

from printer_config.services.document_resolver import (
    _compile_studio_elements_to_html,
    _inject_serial_number_column,
    _resolve_safe_binding,
)


class StudioCompilerSecurityTests(SimpleTestCase):
    def test_allowlisted_bindings_and_blocks_dunder_and_unknown_roots(self):
        ctx = {
            "company": {"name": "Billentra Co"},
            "party": {"name": "Acme Corp"},
            "document_number": "INV-1502E",
            "totals": {"total": "500.00"},
            "settings": {"SECRET_KEY": "leaked"},
        }
        self.assertEqual(_resolve_safe_binding("company.name", ctx), "Billentra Co")
        self.assertEqual(_resolve_safe_binding("document_number", ctx), "INV-1502E")
        self.assertEqual(_resolve_safe_binding("totals.total", ctx), "500.00")
        self.assertEqual(_resolve_safe_binding("settings.SECRET_KEY", ctx), "")
        self.assertEqual(_resolve_safe_binding("company.__class__.__name__", ctx), "")
        self.assertEqual(_resolve_safe_binding("company.__dict__", ctx), "")

    def test_blocks_script_event_handler_and_javascript_urls_and_escapes_html(self):
        elements = [
            {"type": "text", "text": "<script>alert(1)</script>", "fontSize": 14, "color": "#000"},
            {"type": "text", "text": '<img src=x onerror="alert(1)">', "fontSize": 14, "color": "#000"},
            {"type": "text", "text": "javascript:alert(1)", "fontSize": 14, "color": "#000"},
            {"type": "text", "text": "<b>Safe & Escaped</b>", "fontSize": 18, "color": "#1d4ed8"},
            {"type": "unknown_widget", "text": "ignored"},
        ]
        html = _compile_studio_elements_to_html(elements, {})
        self.assertNotIn("<script", html)
        self.assertNotIn("onerror=", html)
        self.assertNotIn("javascript:", html)
        self.assertNotIn("ignored", html)
        self.assertIn("&lt;b&gt;Safe &amp; Escaped&lt;/b&gt;", html)
        self.assertIn("font-size:18px;color:#1d4ed8", html)

    def test_compiled_table_receives_sno_column(self):
        class Item:
            def __init__(self, name, qty, price):
                self.name = name
                self.qty = qty
                self.price = price

        html = _compile_studio_elements_to_html(
            [{"type": "table"}],
            {"items": [Item("Pen", 2, "10.00"), Item("Book", 1, "50.00")]},
        )
        out = _inject_serial_number_column(html)
        self.assertIn(">S No</th>", out)
        self.assertIn(">1</td><td>Pen</td>", out)
        self.assertIn(">2</td><td>Book</td>", out)
