# PHASE 13D-6: FONT COMPATIBILITY REPORT

## Overview
Rendering multilingual text across Indian regional scripts and international alphabets requires precise Unicode font mapping.

---

## 1. Font Asset Topology
- **Universal Indic TrueType Collection (`UniversalIndic.ttc`):**
  - Location: `static/fonts/UniversalIndic.ttc`
  - Subfont 0 maps complex Devanagari, Bengali, Gujarati, Gurmukhi, Tamil, Telugu, Kannada, Malayalam, Odia, and Assamese conjuncts.
- **System Platform Font (`Nirmala.ttc`):**
  - Location: `C:/Windows/Fonts/Nirmala.ttc`
  - Fallback engine automatically binds Nirmala UI when deployed on Windows server infrastructure.
- **Latin / European Fonts:**
  - Standard system Helvetica, Arial, and Inter font families.
- **East Asian Fonts (CJK):**
  - Simplified Chinese (`zh`), Traditional Chinese (`zh_tw`), Japanese (`ja`), and Korean (`ko`) are flagged as `requires_custom_font`. Noto Sans CJK packages will be integrated when those candidate languages are prioritized.

---

## 2. Dynamic Registration Pipeline
Fonts are registered safely via ReportLab's `pdfmetrics`:
```python
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

pdfmetrics.registerFont(TTFont("UniversalIndic", str(font_path), subfontIndex=0))
```
- No hardcoded absolute path assumptions in template code.
- Tested on receipt and invoice PDF rendering with 0 glyph dropouts.

