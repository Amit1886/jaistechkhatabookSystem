import sys, os, io
from pathlib import Path

BASE_DIR = Path('jaistechkhatabookSystem').resolve()
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
import django
django.setup()

from xhtml2pdf import pisa
from core_settings.pdf_unicode_engine import get_static_font_css
import pypdf

font_css = get_static_font_css()
html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
{font_css}
</style>
</head>
<body>
<h1>कर बीजक (Tax Invoice)</h1>
<p>ग्राहकाचे नाव: रमेश कुमार</p>
<p>ગ્રાહકનું નામ: રમેશભાઈ</p>
<p>Total: Rs. 1,250.00</p>
</body>
</html>"""

out = io.BytesIO()
pdf = pisa.CreatePDF(html, dest=out)
print('PDF created, err:', pdf.err, 'size:', len(out.getvalue()))

reader = pypdf.PdfReader(io.BytesIO(out.getvalue()))
text = reader.pages[0].extract_text()
print('Extracted text:', repr(text))

