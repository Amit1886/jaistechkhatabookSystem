import io
import os
from xhtml2pdf import pisa
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

font_path = 'C:/Windows/Fonts/Nirmala.ttc'
if os.path.exists(font_path):
    try:
        pdfmetrics.registerFont(TTFont('NirmalaUI', font_path, subfontIndex=0))
        pdfmetrics.registerFont(TTFont('NirmalaUI-Bold', 'C:/Windows/Fonts/NirmalaB.ttf' if os.path.exists('C:/Windows/Fonts/NirmalaB.ttf') else font_path, subfontIndex=0))
    except Exception as e:
        print('Font registration error:', e)

html = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
@font-face {
    font-family: 'NirmalaUI';
    src: url('C:/Windows/Fonts/Nirmala.ttc#0');
}
body {
    font-family: 'NirmalaUI', sans-serif;
    font-size: 11pt;
}
table { width: 100%; border-collapse: collapse; margin-top: 10px; }
th, td { border: 1px solid #999; padding: 6px; text-align: left; }
th { background-color: #f2f2f2; }
</style>
</head>
<body>
<h1>कर बीजक (TAX INVOICE)</h1>
<p><b>चालान क्र.:</b> INV-2026-001 &nbsp;|&nbsp; <b>दिनांक:</b> 07 अक्टूबर 2026</p>
<p><b>ग्राहक का नाम:</b> शादाब ट्रेडर्स (Shadab Traders) &nbsp;|&nbsp; <b>GSTIN:</b> 09AAACJ1234F1Z5</p>

<table>
<thead>
<tr>
  <th>क्र.सं.</th>
  <th>विवरण (Description)</th>
  <th>मात्रा (Qty)</th>
  <th>दर (Rate)</th>
  <th>कुल राशि (Total)</th>
</tr>
</thead>
<tbody>
<tr>
  <td>1</td>
  <td>पोटैटो चिप्स 50 ग्राम (Potato Chips 50g)</td>
  <td>10</td>
  <td>Rs. 20.00</td>
  <td>Rs. 200.00</td>
</tr>
<tr>
  <td>2</td>
  <td>शुद्ध सरसों तेल 1 लीटर (Mustard Oil 1L)</td>
  <td>5</td>
  <td>Rs. 180.00</td>
  <td>Rs. 900.00</td>
</tr>
</tbody>
</table>

<h3>कुल देय राशि (Grand Total): Rs. 1,100.00</h3>
<p>धन्यवाद! दोबारा पधारें। (Thank you! Visit again.)</p>
</body>
</html>
"""

out = io.BytesIO()
pisa_status = pisa.CreatePDF(html, dest=out, encoding='utf-8')
print("PISA error count:", pisa_status.err)
pdf_bytes = out.getvalue()
print("PDF bytes length:", len(pdf_bytes))
with open("test_xhtml2pdf_nirmala.pdf", "wb") as f:
    f.write(pdf_bytes)
print("Wrote test_xhtml2pdf_nirmala.pdf successfully!")

