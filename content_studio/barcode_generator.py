from io import BytesIO

from barcode import Code128
from barcode.writer import ImageWriter


def generate_barcode(data: str, *, height: int = 90) -> bytes:
    """Generate a scanner-valid Code 128 barcode PNG."""
    payload = str(data or "").strip()
    if not payload or len(payload) > 120:
        raise ValueError("Barcode content must contain 1 to 120 characters.")
    output = BytesIO()
    Code128(payload, writer=ImageWriter()).write(
        output,
        options={
            "module_width": 0.26,
            "module_height": max(10, min(int(height), 300)),
            "quiet_zone": 2.0,
            "font_size": 10,
            "text_distance": 2.0,
            "write_text": True,
        },
    )
    return output.getvalue()