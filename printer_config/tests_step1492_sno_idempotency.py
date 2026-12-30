from django.test import SimpleTestCase

from printer_config.services.document_resolver import _inject_serial_number_column


class UniversalSerialNumberInjectionTests(SimpleTestCase):
    def test_injects_sno_and_sequential_rows(self):
        html = (
            "<table><thead><tr><th>Item</th><th>Qty</th></tr></thead>"
            "<tbody><tr><td>Pen</td><td>2</td></tr><tr><td>Book</td><td>1</td></tr><tr><td>Bag</td><td>3</td></tr></tbody></table>"
        )
        out = _inject_serial_number_column(html)
        self.assertIn(">S No</th>", out)
        self.assertIn(">1</td><td>Pen</td>", out)
        self.assertIn(">2</td><td>Book</td>", out)
        self.assertIn(">3</td><td>Bag</td>", out)

    def test_idempotent_when_called_twice(self):
        html = "<table><thead><tr><th>Item</th></tr></thead><tbody><tr><td>Pen</td></tr></tbody></table>"
        once = _inject_serial_number_column(html)
        twice = _inject_serial_number_column(once)
        self.assertEqual(once, twice)
        self.assertEqual(twice.count("S No"), 1)

    def test_preserves_existing_sno_srno_slno(self):
        for hdr in ("S No", "Sr No", "Sl. No"):
            html = f"<table><thead><tr><th>{hdr}</th><th>Item</th></tr></thead><tbody><tr><td>1</td><td>Pen</td></tr></tbody></table>"
            self.assertEqual(_inject_serial_number_column(html), html)

    def test_skips_colspan_summary_and_empty_rows(self):
        html = (
            "<table><thead><tr><th>Item</th><th>Total</th></tr></thead>"
            '<tbody><tr><td>Pen</td><td>10</td></tr><tr><td colspan="2">Grand Total: 10</td></tr></tbody></table>'
        )
        out = _inject_serial_number_column(html)
        self.assertIn(">1</td><td>Pen</td>", out)
        self.assertIn('<tr><td colspan="2">Grand Total: 10</td></tr>', out)

    def test_leaves_tables_without_thead_or_tbody_untouched(self):
        html = "<table><tr><td>Key</td><td>Value</td></tr></table>"
        self.assertEqual(_inject_serial_number_column(html), html)
