from __future__ import annotations

import base64
import logging
import os
import shutil
import io
from dataclasses import dataclass
from typing import Any, Optional

from django.conf import settings

from core_settings.models import SettingDefinition, SettingValue
from core_settings.services import sync_settings_registry

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class OcrResult:
    ok: bool
    text: str
    provider: str
    error: str = ""
    raw: dict[str, Any] | None = None


def _openai_client():
    try:
        from openai import OpenAI  # type: ignore

        return OpenAI()
    except Exception:
        return None


def _get_global_setting(key: str, default: Any = "") -> Any:
    try:
        sync_settings_registry()
    except Exception:
        pass
    try:
        definition = SettingDefinition.objects.filter(key=key).first()
        if not definition:
            return default
        value_obj = SettingValue.objects.filter(definition=definition, owner__isnull=True).first()
        return value_obj.value if value_obj else definition.default_value
    except Exception:
        return default


def extract_text_from_image_bytes(image_bytes: bytes, *, filename: str = "") -> OcrResult:
    """
    OCR via OpenAI Vision (no extra dependencies).

    Notes:
    - Requires `OPENAI_API_KEY` in environment.
    - In offline desktop mode, this will fail gracefully.
    """
    provider = "openai_vision"
    if not image_bytes:
        return OcrResult(ok=False, text="", provider=provider, error="Empty image")

    api_key = (os.getenv("OPENAI_API_KEY") or "").strip()
    if not api_key:
        # Fallback: local Tesseract OCR if installed (no API key needed).
        try:
            import pytesseract  # type: ignore
            from PIL import Image  # pillow is already in requirements

            tcmd = (os.getenv("TESSERACT_CMD") or "").strip()
            if tcmd:
                try:
                    pytesseract.pytesseract.tesseract_cmd = tcmd  # type: ignore[attr-defined]
                except Exception:
                    pass

            if not shutil.which("tesseract") and not tcmd:
                raise RuntimeError("tesseract_not_found")

            img = Image.open(io.BytesIO(image_bytes))
            text = (pytesseract.image_to_string(img) or "").strip()
            if not text:
                return OcrResult(ok=False, text="", provider="tesseract", error="No text extracted (tesseract)")
            return OcrResult(ok=True, text=text, provider="tesseract", raw={"filename": filename})
        except Exception as e:
            # Fallback 2: Built-in Windows 10/11 Media OCR via PowerShell WinRT (no external install needed)
            win_res = _windows_media_ocr(image_bytes)
            if win_res is not None and win_res.ok:
                return win_res
            return OcrResult(
                ok=False,
                text="",
                provider="tesseract",
                error=(
                    "OCR needs OPENAI_API_KEY, local Tesseract, or Windows Media OCR.\n"
                    f"Tesseract error: {type(e).__name__}: {e}"
                    + (f" | WinOCR: {win_res.error}" if win_res else "")
                ),
            )

    client = _openai_client()
    if not client:
        return OcrResult(ok=False, text="", provider=provider, error="OpenAI client unavailable")

    model = str(_get_global_setting("ocr_model", "") or "").strip() or "gpt-4o-mini"
    try:
        b64 = base64.b64encode(image_bytes).decode("ascii")
        ext = os.path.splitext(filename or "")[1].strip().lower()
        mime = "image/jpeg"
        if ext in {".png"}:
            mime = "image/png"
        elif ext in {".webp"}:
            mime = "image/webp"
        elif ext in {".gif"}:
            mime = "image/gif"
        data_url = f"data:{mime};base64,{b64}"

        resp = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": "You are an OCR engine for invoices. Extract all visible text faithfully. Do not add commentary.",
                },
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Extract the invoice text."},
                        {"type": "image_url", "image_url": {"url": data_url}},
                    ],
                },
            ],
            temperature=0,
        )

        text = ""
        try:
            text = (resp.choices[0].message.content or "").strip()
        except Exception:
            text = ""
        if not text:
            return OcrResult(ok=False, text="", provider=provider, error="No text extracted", raw={"response": resp.model_dump()})
        return OcrResult(ok=True, text=text, provider=provider, raw={"response": resp.model_dump()})
    except Exception as e:
        logger.warning("OpenAI Vision OCR failed (%s); falling back to local OCR", e)
        win_res = _windows_media_ocr(image_bytes)
        if win_res is not None and win_res.ok:
            return win_res
        return OcrResult(ok=False, text="", provider=provider, error=f"{type(e).__name__}: {e}")


def _windows_media_ocr(image_bytes: bytes) -> Optional[OcrResult]:
    """Use built-in Windows 10/11 WinRT Windows.Media.Ocr if running on Windows."""
    if os.name != "nt" or not image_bytes:
        return None
    import subprocess
    import tempfile
    tmp_path = None
    try:
        from PIL import Image
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
            tmp_path = tf.name
            img.save(tf, format="PNG")
        ps_script = f"""
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]
function Await($WinRtTask, $ResultType) {{
  $asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {{ $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' }})[0]
  $netTask = $asTask.MakeGenericMethod($ResultType).Invoke($null, @($WinRtTask))
  $netTask.Wait(-1) | Out-Null
  $netTask.Result
}}
$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync('{tmp_path}')) ([Windows.Storage.StorageFile])
$stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
$result = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
Write-Output $result.Text
"""
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=20,
        )
        text = (proc.stdout or "").strip()
        if proc.returncode == 0 and text:
            return OcrResult(ok=True, text=text, provider="windows_media_ocr")
        return OcrResult(ok=False, text="", provider="windows_media_ocr", error=(proc.stderr or "No text").strip()[:200])
    except Exception as exc:
        return OcrResult(ok=False, text="", provider="windows_media_ocr", error=f"{type(exc).__name__}: {exc}")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass


def extract_text_from_image_file(file_obj) -> OcrResult:
    try:
        image_bytes = file_obj.read()
    except Exception:
        image_bytes = b""
    return extract_text_from_image_bytes(image_bytes, filename=getattr(file_obj, "name", "") or "")


def extract_text_from_pdf_bytes(pdf_bytes: bytes, *, filename: str = "") -> OcrResult:
    """
    Best-effort PDF extraction.

    - Prefer native text extraction via PyMuPDF (fast).
    - If PyMuPDF isn't available, returns a clear error so the UI can guide setup.
    """
    provider = "pymupdf"
    if not pdf_bytes:
        return OcrResult(ok=False, text="", provider=provider, error="Empty PDF")

    try:
        import fitz  # type: ignore
    except Exception:
        return OcrResult(ok=False, text="", provider=provider, error="PyMuPDF not installed (install pymupdf)")

    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        page_count = int(doc.page_count or 0)
        texts = []
        for i in range(min(3, page_count)):
            page = doc.load_page(i)
            t = (page.get_text("text") or "").strip()
            if t:
                texts.append(t)
        doc.close()
        text = "\n\n".join(texts).strip()
        if not text:
            return OcrResult(ok=False, text="", provider=provider, error="No text extracted from PDF (scanned image PDF?)")
        return OcrResult(ok=True, text=text, provider=provider, raw={"pages": min(3, page_count)})
    except Exception as e:
        logger.exception("PDF extraction failed")
        return OcrResult(ok=False, text="", provider=provider, error=f"{type(e).__name__}: {e}")
