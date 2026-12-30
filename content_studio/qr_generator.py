from io import BytesIO

import qrcode
from PIL import Image


def generate_qr(data: str, size: int = 200) -> bytes:
    """Generate a real PNG QR code for a Studio element or export."""
    payload = str(data or "").strip()
    if not payload:
        raise ValueError("QR code content cannot be empty.")
    size = max(32, min(int(size or 200), 2048))
    code = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=2)
    code.add_data(payload)
    code.make(fit=True)
    image = code.make_image(fill_color="#111827", back_color="white").convert("RGBA")
    image = image.resize((size, size), Image.Resampling.NEAREST)
    output = BytesIO()
    image.save(output, format="PNG", optimize=True)
    return output.getvalue()


def generate_batch_qr(items: list, size: int = 200) -> list:
    return [generate_qr(item, size) for item in items]