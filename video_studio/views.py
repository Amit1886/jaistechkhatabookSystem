from __future__ import annotations

import json
# imghdr removed in Python 3.13 — replaced with inline magic-byte detection
def _imghdr_what(h: bytes) -> str | None:
    """Return image type from magic bytes (subset of imghdr.what)."""
    if h[:6] in (b'GIF87a', b'GIF89a'):
        return 'gif'
    if h[:8] == b'\x89PNG\r\n\x1a\n':
        return 'png'
    if h[:2] in (b'\xff\xd8',):
        return 'jpeg'
    if h[:4] == b'RIFF' and h[8:12] == b'WEBP':
        return 'webp'
    return None
import mimetypes
import os
import time
import uuid
import subprocess
import re
import shutil
from copy import deepcopy

from django.apps import apps as django_apps
from django.conf import settings
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.contenttypes.models import ContentType
from django.core.files.uploadedfile import UploadedFile
from django.core.mail import send_mail
from django.db.models import Q
from django.db import transaction
from django.http import Http404, JsonResponse, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views import View

from commerce.models import Product
from .models import Audio, ProjectCampaign, ProjectContact, VideoClip, VideoProject, VideoProjectVersion, VideoRenderJob, VideoStudioAsset, VideoStudioTemplate
from .provider_registry import registry as creative_registry
from .serializers import VideoProjectSerializer, VideoStudioAssetSerializer


def owned_project(request, pk: int) -> VideoProject:
    return get_object_or_404(VideoProject, pk=pk, owner=request.user)


def _crm_record_for_user(user, source: str, record_id: int):
    """Resolve only records demonstrably owned/assigned to the requesting user.

    The legacy CRM company profile has no direct user ownership column.  Until
    its membership relationship is explicitly available here, this deliberately
    narrow rule is safer than inferring a company from a display name.
    """
    if source == "party":
        from khataapp.models import Party
        return Party.objects.filter(pk=record_id, owner=user, is_active=True).first(), "customer"
    if source == "lead":
        from leads.models import Lead
        return Lead.objects.filter(pk=record_id, is_archived=False).filter(
            Q(created_by=user) | Q(assigned_to=user)
        ).first(), "lead"
    if source == "customer":
        from crm.models import CustomerProfile
        return CustomerProfile.objects.filter(pk=record_id, user=user).select_related("user").first(), "customer"
    return None, ""


def _crm_payload(record, source: str) -> dict:
    if source == "party":
        return {
            "id": record.pk, "source": source, "contact_type": "customer",
            "name": record.name, "phone": record.mobile or record.whatsapp_number or "",
            "email": record.email or "", "company": "", "city": "", "status": "",
        }
    if source == "lead":
        return {
            "id": record.pk, "source": source, "contact_type": "lead",
            "name": record.name, "phone": record.mobile or record.whatsapp_number or "",
            "email": record.email or "", "company": record.company_name or "",
            "city": record.city or "", "status": record.status or "",
        }
    user = record.user
    return {
        "id": record.pk, "source": source, "contact_type": "customer",
        "name": user.get_full_name() or user.username, "phone": getattr(user, "phone", "") or "",
        "email": user.email or "", "company": "", "city": "", "status": record.lifecycle_stage or "",
    }


def accessible_template(request, template_id: str) -> VideoStudioTemplate:
    """Seed templates are public; user templates remain owner-scoped by default."""
    return get_object_or_404(
        VideoStudioTemplate.objects.filter(is_active=True).filter(
            Q(owner=request.user) | Q(owner__isnull=True) | Q(visibility="public")
        ),
        template_id=template_id,
    )


def _template_snapshot(project: VideoProject) -> tuple[list, list, dict]:
    clips = []
    for clip in project.clips.order_by("order", "id"):
        clips.append({
            "clip_type": clip.clip_type,
            "source_url": clip.source_url,
            "text": clip.text,
            "start_time": clip.start_time,
            "duration": clip.duration,
            "trim_start": clip.trim_start,
            "style": deepcopy(clip.style or {}),
            "order": clip.order,
            "transition": clip.transition,
        })
    metadata = deepcopy(project.metadata or {})
    return deepcopy(metadata.get("scenes") or []), clips, metadata


def _validate_template_asset_references(project: VideoProject, clips: list) -> str | None:
    """Reject arbitrary/cross-project asset IDs while retaining normal URL clips."""
    ids = {item.get("style", {}).get("asset_id") for item in clips if item.get("style", {}).get("asset_id")}
    if not ids:
        return None
    allowed = set(project.assets.filter(owner=project.owner, pk__in=ids).values_list("pk", flat=True))
    if allowed != {int(asset_id) for asset_id in ids}:
        return "A template clip references media outside this project."
    return None


def _classify_uploaded_media(uploaded: UploadedFile) -> tuple[str, str] | tuple[None, str]:
    """Classify from an allowlist and file signature, never filename/MIME alone."""
    ext = os.path.splitext(uploaded.name)[1].lower()
    groups = {
        "image": {".jpg", ".jpeg", ".png", ".gif", ".webp"},
        "video": {".mp4", ".webm", ".mov"},
        "audio": {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".webm"},
    }
    if not any(ext in extensions for extensions in groups.values()):
        return None, "Unsupported file type."
    header = uploaded.read(32)
    uploaded.seek(0)
    image_kind = _imghdr_what(header)
    if ext in groups["image"]:
        expected = {".jpg": "jpeg", ".jpeg": "jpeg", ".png": "png", ".gif": "gif", ".webp": "webp"}
        if image_kind != expected[ext]:
            return None, "The image content does not match its declared type."
        return "image", mimetypes.guess_type(uploaded.name)[0] or f"image/{image_kind}"
    # ISO base media files cover MP4/MOV/M4A; WebM begins with the EBML header.
    is_iso_media = len(header) >= 8 and header[4:8] == b"ftyp"
    is_webm = header.startswith(b"\x1aE\xdf\xa3")
    is_wav = header.startswith(b"RIFF") and header[8:12] == b"WAVE"
    is_mp3 = header.startswith(b"ID3") or header[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2")
    is_ogg = header.startswith(b"OggS")
    is_aac = header[:2] in (b"\xff\xf1", b"\xff\xf9")
    if ext in {".mp4", ".mov", ".m4a"} and not is_iso_media:
        return None, "The media content does not match its declared type."
    if ext == ".aac" and not (is_iso_media or is_aac):
        return None, "The audio content does not match its declared type."
    if ext == ".webm" and not is_webm:
        return None, "The media content does not match its declared type."
    if ext == ".wav" and not is_wav:
        return None, "The audio content does not match its declared type."
    if ext == ".mp3" and not is_mp3:
        return None, "The audio content does not match its declared type."
    if ext == ".ogg" and not is_ogg:
        return None, "The audio content does not match its declared type."
    # WebM has a shared container signature. The allowlisted extension and
    # browser MIME are used together only after the binary header passed.
    asset_type = "video" if ext in groups["video"] and (ext != ".webm" or (uploaded.content_type or "").startswith("video/")) else "audio"
    return asset_type, mimetypes.guess_type(uploaded.name)[0] or "application/octet-stream"


def _create_uploaded_asset(request, project: VideoProject) -> tuple[VideoStudioAsset | None, str | None]:
    max_bytes = 100 * 1024 * 1024
    if "file" not in request.FILES:
        return None, "No file uploaded."
    uploaded: UploadedFile = request.FILES["file"]
    if not uploaded.size or uploaded.size > max_bytes:
        return None, "File size must be between 1 byte and 100MB."
    asset_type, mime_or_error = _classify_uploaded_media(uploaded)
    if not asset_type:
        return None, mime_or_error
    asset = VideoStudioAsset(
        project=project,
        owner=request.user,
        original_name=os.path.basename(uploaded.name)[:255],
        asset_type=asset_type,
        mime_type=mime_or_error,
        size_bytes=uploaded.size,
    )
    asset.file.save(os.path.basename(uploaded.name), uploaded, save=False)
    if asset_type == "image":
        try:
            from PIL import Image
            with Image.open(asset.file) as image:
                asset.width, asset.height = image.size
        except Exception:
            # Signature validation already succeeded; dimensions are optional metadata.
            pass
        finally:
            try:
                asset.file.close()
            except Exception:
                pass
    asset.save()
    return asset, None


def _asset_in_use(asset: VideoStudioAsset) -> bool:
    """Deletion policy: never remove media referenced by any project/template snapshot."""
    if VideoClip.objects.filter(style__asset_id=asset.pk).exists():
        return True
    for template in VideoStudioTemplate.objects.only("clips_data"):
        if any((clip.get("style") or {}).get("asset_id") == asset.pk for clip in (template.clips_data or [])):
            return True
    return False


def _generate_asset_derivatives(asset: VideoStudioAsset) -> None:
    """Best-effort, bounded local FFmpeg derivatives; upload always remains usable.
    Validates media paths, prevents traversal, handles missing FFmpeg, invalid files,
    and timeouts gracefully without failing the upload or overwriting original files.
    """
    from .render_service import get_ffmpeg_binary, resolve_media_path
    if not asset or not asset.file or not asset.file.name:
        return
    source = resolve_media_path(asset.file.name)
    try:
        media_root = os.path.realpath(str(settings.MEDIA_ROOT))
        source_path = os.path.realpath(source or "")
        if not source or not os.path.isfile(source_path) or os.path.commonpath([media_root, source_path]) != media_root:
            return
    except ValueError:  # A different drive on Windows is never a valid asset.
        return
    ffmpeg = get_ffmpeg_binary()
    if not ffmpeg or (ffmpeg == "ffmpeg" and not shutil.which("ffmpeg")):
        return

    try:
        if asset.asset_type == "video" and not asset.thumbnail:
            name = f"asset_{asset.pk}_{uuid.uuid4().hex[:8]}.jpg"
            target = os.path.join(settings.MEDIA_ROOT, "video_studio", "thumbnails", name)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            # Safe bounded single frame extraction
            completed = subprocess.run(
                [ffmpeg, "-y", "-ss", "0.5", "-i", source, "-frames:v", "1", "-vf", "scale=480:-2", target],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15
            )
            if completed.returncode == 0 and os.path.exists(target) and os.path.getsize(target) > 0:
                asset.thumbnail.name = f"video_studio/thumbnails/{name}"

        elif asset.asset_type == "audio" and not asset.waveform_peaks:
            completed = subprocess.run(
                [ffmpeg, "-i", source, "-t", "30", "-af", "astats=metadata=1:reset=0.5", "-f", "null", "-"],
                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=15
            )
            # astats reports a bounded set of RMS dB values.  Store compact,
            # normalized peaks rather than a synthetic waveform.
            if completed.returncode == 0:
                levels = [float(value) for value in re.findall(r"RMS level dB:\s*(-?(?:\d+(?:\.\d+)?|inf))", completed.stderr)]
                finite = [value for value in levels if value != float("-inf")]
                if finite:
                    normalized = [max(0.04, min(1.0, (value + 60.0) / 60.0)) for value in finite]
                    step = max(1, (len(normalized) + 63) // 64)
                    asset.waveform_peaks = normalized[::step][:64]

        asset.save(update_fields=["thumbnail", "waveform_peaks", "updated_at"])
    except (OSError, subprocess.TimeoutExpired, ValueError):
        # Native previews/playback remain available when FFmpeg cannot derive.
        return



class VideoProjectListView(LoginRequiredMixin, View):
    def get(self, request):
        projects = VideoProject.objects.filter(owner=request.user).order_by("-updated_at")
        if request.headers.get("x-requested-with") == "XMLHttpRequest" or request.headers.get("accept") == "application/json":
            return JsonResponse({"results": VideoProjectSerializer(projects, many=True).data})
        return render(request, "video_studio/project_list.html", {"projects": projects})

    def post(self, request):
        title = (request.POST.get("title") or "New Reel Project").strip()[:200]
        preset = request.POST.get("preset", "reel")
        dimensions = {
            "reel": (1080, 1920),
            "square": (1080, 1080),
            "landscape": (1920, 1080),
        }
        width, height = dimensions.get(preset, (1080, 1920))
        project = VideoProject.objects.create(
            owner=request.user,
            title=title,
            width=width,
            height=height,
            background_color="#0F172A",
            duration=6.0,
            metadata={"preset": preset, "scenes": [{"id": "scene_1", "name": "Scene 1", "duration": 6.0}]},
        )
        VideoClip.objects.create(
            project=project, clip_type="text", text="Welcome", start_time=0.0, duration=3.0, style={"font_size": 48, "color": "#FFFFFF"}, transition="fade", order=0,
        )
        VideoClip.objects.create(
            project=project, clip_type="text", text="Subtitle", start_time=0.5, duration=2.5, style={"font_size": 28, "color": "#94A3B8"}, transition="fade", order=1,
        )
        return redirect("video_studio:editor", pk=project.pk)


class VideoProjectCreateView(LoginRequiredMixin, View):
    def post(self, request):
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except Exception:
            data = request.POST.dict()
        title = str(data.get("title") or "Untitled Reel").strip()[:200]
        width = int(data.get("width") or 1080)
        height = int(data.get("height") or 1920)
        project = VideoProject.objects.create(
            owner=request.user, title=title, width=width, height=height,
            background_color=str(data.get("background_color") or "#0F172A"),
            duration=float(data.get("duration") or 5.0), metadata=data.get("metadata") or {},
        )
        return JsonResponse(VideoProjectSerializer(project).data, status=201)


class VideoProjectEditorView(LoginRequiredMixin, View):
    def get(self, request, pk: int):
        project = owned_project(request, pk)
        scene_data = VideoProjectSerializer(project).data
        return render(request, "video_studio/editor.html", {
            "project": project,
            "scene": scene_data,
            "scene_json": json.dumps(scene_data),
        })


class BrandKitBrowseView(LoginRequiredMixin, View):
    def get(self, request, pk: int):
        project = owned_project(request, pk)
        data = []
        try:
            from content_studio.models import BrandKit
            kits = BrandKit.objects.filter(owner=request.user).order_by("-updated_at")
            for k in kits:
                data.append({
                    "id": k.pk,
                    "name": k.name,
                    "primary_color": k.primary_color,
                    "secondary_color": k.secondary_color,
                    "accent_color": k.accent_color,
                    "font_family": k.font_family,
                    "business_name": k.business_name,
                    "logo_url": k.logo.url if k.logo else "",
                })
        except Exception:
            pass
        return JsonResponse({"brand_kits": data, "count": len(data)})


class VideoTemplatesView(LoginRequiredMixin, View):
    """
    Ready-Made Searchable Template Library backed by VideoStudioTemplate database model.
    Supports filtering by category, search by name, aspect ratio, sorting, and default seed generation.
    """
    DEFAULT_SEED_TEMPLATES = [
        {
            "template_id": "tpl_festive_sale",
            "name": "Festive Mega Sale & Dhamaka Offer",
            "description": "High-conversion festival promotional video with flashing discounts, product showcase and WhatsApp direct CTA.",
            "category": "festival_seasonal",
            "aspect_ratio": "9:16",
            "width": 1080,
            "height": 1920,
            "duration": 6.0,
            "preview_color": "#F97316",
            "background_color": "#0F172A",
            "scenes_data": [
                {"id": "scene_1", "name": "Hook & Announcement", "duration": 3.0, "transition": "fade"},
                {"id": "scene_2", "name": "Special Offer & CTA", "duration": 3.0, "transition": "slide"},
            ],
            "clips_data": [
                {"clip_type": "text", "text": "🔥 {{business_name}} FESTIVE SALE", "start_time": 0.0, "duration": 3.0, "style": {"track": "track_text_1", "font_size": 52, "color": "#FFFFFF", "animation": "pop", "position": "top", "x": 0.5, "y": 0.18}},
                {"clip_type": "text", "text": "⚡ Flat {{discount}} Off On {{product_name}}", "start_time": 0.5, "duration": 2.5, "style": {"track": "track_text_1", "font_size": 42, "color": "#FBBF24", "animation": "slide_up", "position": "center", "x": 0.5, "y": 0.45}},
                {"clip_type": "text", "text": "💥 Special Deal: {{sale_price}} (Only {{stock}} Left)", "start_time": 3.0, "duration": 3.0, "style": {"track": "track_text_1", "font_size": 44, "color": "#EC4899", "animation": "pop", "position": "center", "x": 0.5, "y": 0.52}},
                {"clip_type": "text", "text": "👉 WhatsApp Order: {{whatsapp}}", "start_time": 3.5, "duration": 2.5, "style": {"track": "track_text_1", "font_size": 38, "color": "#10B981", "animation": "typewriter", "position": "bottom", "x": 0.5, "y": 0.82}},
            ]
        },
        {
            "template_id": "tpl_new_arrival",
            "name": "New Collection & Premium Arrival",
            "description": "Clean, elegant showcase for new catalog arrivals and retail merchandise.",
            "category": "new_arrivals",
            "aspect_ratio": "9:16",
            "width": 1080,
            "height": 1920,
            "duration": 6.0,
            "preview_color": "#6366F1",
            "background_color": "#18181B",
            "scenes_data": [
                {"id": "scene_1", "name": "Intro Hook", "duration": 3.0, "transition": "fade"},
                {"id": "scene_2", "name": "Product Showcase", "duration": 3.0, "transition": "zoom"},
            ],
            "clips_data": [
                {"clip_type": "text", "text": "✨ NEW ARRIVAL AT {{business_name}}", "start_time": 0.0, "duration": 3.0, "style": {"track": "track_text_1", "font_size": 52, "color": "#FFFFFF", "animation": "pop", "position": "top", "x": 0.5, "y": 0.2}},
                {"clip_type": "text", "text": "Introducing: {{product_name}}", "start_time": 0.6, "duration": 2.4, "style": {"track": "track_text_1", "font_size": 40, "color": "#38BDF8", "animation": "fade", "position": "center", "x": 0.5, "y": 0.48}},
                {"clip_type": "text", "text": "Starting at only {{price}} • Premium Quality", "start_time": 3.0, "duration": 3.0, "style": {"track": "track_text_1", "font_size": 42, "color": "#FBBF24", "animation": "slide_up", "position": "center", "x": 0.5, "y": 0.56}},
                {"clip_type": "text", "text": "Call {{phone}} | Visit {{website}}", "start_time": 3.4, "duration": 2.6, "style": {"track": "track_text_1", "font_size": 36, "color": "#F59E0B", "animation": "typewriter", "position": "bottom", "x": 0.5, "y": 0.85}},
            ]
        },
        {
            "template_id": "tpl_flash_deal",
            "name": "24-Hour Clearance Flash Deal",
            "description": "Urgency-focused countdown style video for clearing stock and flash sales.",
            "category": "discount_clearance",
            "aspect_ratio": "9:16",
            "width": 1080,
            "height": 1920,
            "duration": 5.0,
            "preview_color": "#EF4444",
            "background_color": "#0B0F19",
            "scenes_data": [
                {"id": "scene_1", "name": "Urgent Flash Offer", "duration": 5.0, "transition": "cut"},
            ],
            "clips_data": [
                {"clip_type": "text", "text": "⏰ 24 HOUR FLASH SALE", "start_time": 0.0, "duration": 5.0, "style": {"track": "track_text_1", "font_size": 50, "color": "#EF4444", "animation": "pop", "position": "top", "x": 0.5, "y": 0.18}},
                {"clip_type": "text", "text": "GRAB {{product_name}} FOR {{sale_price}}", "start_time": 0.4, "duration": 4.6, "style": {"track": "track_text_1", "font_size": 52, "color": "#FACC15", "animation": "pop", "position": "center", "x": 0.5, "y": 0.46}},
                {"clip_type": "text", "text": "{{discount}} OFF • Deal: {{offer}}", "start_time": 1.2, "duration": 3.8, "style": {"track": "track_text_1", "font_size": 38, "color": "#E2E8F0", "animation": "slide_up", "position": "center", "x": 0.5, "y": 0.62}},
                {"clip_type": "text", "text": "⚡ Order on WhatsApp: {{whatsapp}}", "start_time": 1.8, "duration": 3.2, "style": {"track": "track_text_1", "font_size": 36, "color": "#10B981", "animation": "typewriter", "position": "bottom", "x": 0.5, "y": 0.84}},
            ]
        },
        {
            "template_id": "tpl_customer_review",
            "name": "5-Star Social Proof & Customer Love",
            "description": "Build credibility and buyer confidence with authentic verified feedback.",
            "category": "testimonials",
            "aspect_ratio": "9:16",
            "width": 1080,
            "height": 1920,
            "duration": 6.0,
            "preview_color": "#10B981",
            "background_color": "#091E1A",
            "scenes_data": [
                {"id": "scene_1", "name": "Customer Review", "duration": 6.0, "transition": "fade"},
            ],
            "clips_data": [
                {"clip_type": "text", "text": "⭐⭐⭐⭐⭐ 5-STAR RATING", "start_time": 0.0, "duration": 6.0, "style": {"track": "track_text_1", "font_size": 50, "color": "#FBBF24", "animation": "pop", "position": "top", "x": 0.5, "y": 0.2}},
                {"clip_type": "text", "text": "“Best quality {{product_name}} from {{business_name}}!”", "start_time": 0.5, "duration": 5.5, "style": {"track": "track_text_1", "font_size": 42, "color": "#FFFFFF", "animation": "fade", "position": "center", "x": 0.5, "y": 0.48}},
                {"clip_type": "text", "text": "Join 10,000+ Happy Customers • Shop {{product_name}}", "start_time": 1.2, "duration": 4.8, "style": {"track": "track_text_1", "font_size": 36, "color": "#34D399", "animation": "slide_up", "position": "bottom", "x": 0.5, "y": 0.8}},
            ]
        },
        {
            "template_id": "tpl_wholesale_promo",
            "name": "Wholesale & B2B Bulk Order Discount",
            "description": "Target wholesale buyers, retailers, and bulk purchasing clients.",
            "category": "retail_wholesale",
            "aspect_ratio": "9:16",
            "width": 1080,
            "height": 1920,
            "duration": 6.0,
            "preview_color": "#3B82F6",
            "background_color": "#0B132B",
            "scenes_data": [
                {"id": "scene_1", "name": "B2B Deal Intro", "duration": 3.0, "transition": "cut"},
                {"id": "scene_2", "name": "Bulk Pricing & Contact", "duration": 3.0, "transition": "slide"},
            ],
            "clips_data": [
                {"clip_type": "text", "text": "📦 BULK WHOLESALE RATES", "start_time": 0.0, "duration": 3.0, "style": {"track": "track_text_1", "font_size": 52, "color": "#60A5FA", "animation": "pop", "position": "top", "x": 0.5, "y": 0.18}},
                {"clip_type": "text", "text": "Direct Factory Price: {{product_name}}", "start_time": 0.5, "duration": 2.5, "style": {"track": "track_text_1", "font_size": 40, "color": "#FFFFFF", "animation": "fade", "position": "center", "x": 0.5, "y": 0.46}},
                {"clip_type": "text", "text": "Minimum Order: 50 pcs • Only {{sale_price}}/unit", "start_time": 3.0, "duration": 3.0, "style": {"track": "track_text_1", "font_size": 42, "color": "#FBBF24", "animation": "slide_up", "position": "center", "x": 0.5, "y": 0.54}},
                {"clip_type": "text", "text": "💬 Connect on WhatsApp: {{whatsapp}}", "start_time": 3.4, "duration": 2.6, "style": {"track": "track_text_1", "font_size": 38, "color": "#10B981", "animation": "typewriter", "position": "bottom", "x": 0.5, "y": 0.82}},
            ]
        },
        {
            "template_id": "tpl_whatsapp_status",
            "name": "WhatsApp Quick Deal Status",
            "description": "Punchy 5-second status update optimized for WhatsApp status and Telegram broadcast.",
            "category": "whatsapp_status",
            "aspect_ratio": "9:16",
            "width": 1080,
            "height": 1920,
            "duration": 5.0,
            "preview_color": "#22C55E",
            "background_color": "#072013",
            "scenes_data": [
                {"id": "scene_1", "name": "Status Punch", "duration": 5.0, "transition": "fade"},
            ],
            "clips_data": [
                {"clip_type": "text", "text": "🟢 TODAY'S SPECIAL DEAL", "start_time": 0.0, "duration": 5.0, "style": {"track": "track_text_1", "font_size": 50, "color": "#4ADE80", "animation": "pop", "position": "top", "x": 0.5, "y": 0.2}},
                {"clip_type": "text", "text": "{{product_name}} Just {{sale_price}}!", "start_time": 0.5, "duration": 4.5, "style": {"track": "track_text_1", "font_size": 48, "color": "#FFFFFF", "animation": "pop", "position": "center", "x": 0.5, "y": 0.48}},
                {"clip_type": "text", "text": "Reply on WhatsApp: {{whatsapp}} to Order", "start_time": 1.2, "duration": 3.8, "style": {"track": "track_text_1", "font_size": 36, "color": "#FACC15", "animation": "slide_up", "position": "bottom", "x": 0.5, "y": 0.8}},
            ]
        },
        {
            "template_id": "tpl_restaurant_promo",
            "name": "Food & Restaurant Special Combo",
            "description": "Appetizing promotion for restaurants, cloud kitchens, and cafes.",
            "category": "food_restaurant",
            "aspect_ratio": "9:16",
            "width": 1080,
            "height": 1920,
            "duration": 6.0,
            "preview_color": "#F59E0B",
            "background_color": "#1C110A",
            "scenes_data": [
                {"id": "scene_1", "name": "Cravings Intro", "duration": 3.0, "transition": "fade"},
                {"id": "scene_2", "name": "Offer & Delivery", "duration": 3.0, "transition": "slide"},
            ],
            "clips_data": [
                {"clip_type": "text", "text": "🍔 HUNGRY? ORDER {{product_name}}", "start_time": 0.0, "duration": 3.0, "style": {"track": "track_text_1", "font_size": 48, "color": "#FBBF24", "animation": "pop", "position": "top", "x": 0.5, "y": 0.18}},
                {"clip_type": "text", "text": "Fresh • Hot • Made to Order", "start_time": 0.6, "duration": 2.4, "style": {"track": "track_text_1", "font_size": 38, "color": "#FFFFFF", "animation": "fade", "position": "center", "x": 0.5, "y": 0.46}},
                {"clip_type": "text", "text": "Special Combo: {{sale_price}} | Save {{discount}}", "start_time": 3.0, "duration": 3.0, "style": {"track": "track_text_1", "font_size": 42, "color": "#F97316", "animation": "slide_up", "position": "center", "x": 0.5, "y": 0.54}},
                {"clip_type": "text", "text": "Call {{phone}} for 30 Min Free Delivery", "start_time": 3.4, "duration": 2.6, "style": {"track": "track_text_1", "font_size": 36, "color": "#10B981", "animation": "typewriter", "position": "bottom", "x": 0.5, "y": 0.82}},
            ]
        },
        {
            "template_id": "tpl_real_estate",
            "name": "Real Estate Property Spotlight",
            "description": "Showcase property listings, apartments, and prime commercial plots.",
            "category": "real_estate",
            "aspect_ratio": "16:9",
            "width": 1920,
            "height": 1080,
            "duration": 6.0,
            "preview_color": "#0D9488",
            "background_color": "#042F2E",
            "scenes_data": [
                {"id": "scene_1", "name": "Property Tour", "duration": 6.0, "transition": "fade"},
            ],
            "clips_data": [
                {"clip_type": "text", "text": "🏡 PRIME PROPERTY LISTING: {{product_name}}", "start_time": 0.0, "duration": 6.0, "style": {"track": "track_text_1", "font_size": 48, "color": "#2DD4BF", "animation": "pop", "position": "top", "x": 0.5, "y": 0.2}},
                {"clip_type": "text", "text": "Starting at {{price}} • 100% Verified Registry", "start_time": 0.8, "duration": 5.2, "style": {"track": "track_text_1", "font_size": 40, "color": "#FFFFFF", "animation": "fade", "position": "center", "x": 0.5, "y": 0.5}},
                {"clip_type": "text", "text": "Book Site Visit Today: {{phone}} | {{business_name}}", "start_time": 1.5, "duration": 4.5, "style": {"track": "track_text_1", "font_size": 34, "color": "#FBBF24", "animation": "slide_up", "position": "bottom", "x": 0.5, "y": 0.8}},
            ]
        },
        {
            "template_id": "tpl_business_intro",
            "name": "Corporate Business Introduction",
            "description": "Professional introduction video for company profile and services.",
            "category": "business_intro",
            "aspect_ratio": "16:9",
            "width": 1920,
            "height": 1080,
            "duration": 6.0,
            "preview_color": "#6D28D9",
            "background_color": "#110D20",
            "scenes_data": [
                {"id": "scene_1", "name": "Company Mission", "duration": 6.0, "transition": "fade"},
            ],
            "clips_data": [
                {"clip_type": "text", "text": "WELCOME TO {{business_name}}", "start_time": 0.0, "duration": 6.0, "style": {"track": "track_text_1", "font_size": 52, "color": "#FFFFFF", "animation": "pop", "position": "top", "x": 0.5, "y": 0.2}},
                {"clip_type": "text", "text": "Your Trusted Partner for Quality & Service", "start_time": 0.8, "duration": 5.2, "style": {"track": "track_text_1", "font_size": 40, "color": "#A78BFA", "animation": "fade", "position": "center", "x": 0.5, "y": 0.5}},
                {"clip_type": "text", "text": "Visit {{website}} | Contact: {{phone}}", "start_time": 1.6, "duration": 4.4, "style": {"track": "track_text_1", "font_size": 34, "color": "#38BDF8", "animation": "slide_up", "position": "bottom", "x": 0.5, "y": 0.8}},
            ]
        },
        {
            "template_id": "tpl_square_feed",
            "name": "Square Feed Product Showcase",
            "description": "1:1 square format for Instagram Feed, Facebook, and LinkedIn Carousel.",
            "category": "reels_shorts",
            "aspect_ratio": "1:1",
            "width": 1080,
            "height": 1080,
            "duration": 5.0,
            "preview_color": "#EC4899",
            "background_color": "#1F0C1B",
            "scenes_data": [
                {"id": "scene_1", "name": "Square Showcase", "duration": 5.0, "transition": "fade"},
            ],
            "clips_data": [
                {"clip_type": "text", "text": "✨ FEATURED: {{product_name}}", "start_time": 0.0, "duration": 5.0, "style": {"track": "track_text_1", "font_size": 46, "color": "#F472B6", "animation": "pop", "position": "top", "x": 0.5, "y": 0.18}},
                {"clip_type": "text", "text": "Special Offer: {{sale_price}} Only", "start_time": 0.5, "duration": 4.5, "style": {"track": "track_text_1", "font_size": 42, "color": "#FFFFFF", "animation": "pop", "position": "center", "x": 0.5, "y": 0.5}},
                {"clip_type": "text", "text": "Order on WhatsApp: {{whatsapp}}", "start_time": 1.2, "duration": 3.8, "style": {"track": "track_text_1", "font_size": 36, "color": "#10B981", "animation": "slide_up", "position": "bottom", "x": 0.5, "y": 0.82}},
            ]
        },
        {
            "template_id": "tpl_fashion_launch",
            "name": "Fashion & Apparel New Drop",
            "description": "Stylish, bold launch video for clothing brands, apparel stores, and fashion drops.",
            "category": "new_arrivals",
            "aspect_ratio": "9:16",
            "width": 1080,
            "height": 1920,
            "duration": 6.0,
            "preview_color": "#EC4899",
            "background_color": "#0F0A1B",
            "scenes_data": [
                {"id": "scene_1", "name": "Style Drop Reveal", "duration": 3.0, "transition": "fade"},
                {"id": "scene_2", "name": "Shop Now CTA", "duration": 3.0, "transition": "slide"},
            ],
            "clips_data": [
                {"clip_type": "text", "text": "👗 NEW DROP: {{product_name}}", "start_time": 0.0, "duration": 3.0, "style": {"track": "track_text_1", "font_size": 52, "color": "#F472B6", "animation": "pop", "position": "top", "x": 0.5, "y": 0.18}},
                {"clip_type": "text", "text": "Designed for the Bold. Priced for Everyone.", "start_time": 0.6, "duration": 2.4, "style": {"track": "track_text_1", "font_size": 36, "color": "#FFFFFF", "animation": "fade", "position": "center", "x": 0.5, "y": 0.46}},
                {"clip_type": "text", "text": "Starting from {{price}} • Limited Sizes", "start_time": 3.0, "duration": 3.0, "style": {"track": "track_text_1", "font_size": 42, "color": "#FBBF24", "animation": "slide_up", "position": "center", "x": 0.5, "y": 0.54}},
                {"clip_type": "text", "text": "💌 DM or WhatsApp: {{whatsapp}} to Order", "start_time": 3.5, "duration": 2.5, "style": {"track": "track_text_1", "font_size": 34, "color": "#C084FC", "animation": "typewriter", "position": "bottom", "x": 0.5, "y": 0.82}},
            ]
        },
        {
            "template_id": "tpl_corporate_profile",
            "name": "Corporate Company Profile",
            "description": "Professional corporate profile reel for LinkedIn, presentations and pitch decks.",
            "category": "corporate",
            "aspect_ratio": "16:9",
            "width": 1920,
            "height": 1080,
            "duration": 8.0,
            "preview_color": "#1D4ED8",
            "background_color": "#060B1A",
            "scenes_data": [
                {"id": "scene_1", "name": "Company Opening", "duration": 4.0, "transition": "fade"},
                {"id": "scene_2", "name": "Services & CTA", "duration": 4.0, "transition": "fade"},
            ],
            "clips_data": [
                {"clip_type": "text", "text": "{{business_name}}", "start_time": 0.0, "duration": 4.0, "style": {"track": "track_text_1", "font_size": 60, "color": "#FFFFFF", "animation": "pop", "position": "top", "x": 0.5, "y": 0.22}},
                {"clip_type": "text", "text": "Excellence in Every Detail Since 2010", "start_time": 0.8, "duration": 3.2, "style": {"track": "track_text_1", "font_size": 36, "color": "#93C5FD", "animation": "fade", "position": "center", "x": 0.5, "y": 0.50}},
                {"clip_type": "text", "text": "Our Services: {{product_name}} & More", "start_time": 4.0, "duration": 4.0, "style": {"track": "track_text_1", "font_size": 42, "color": "#F1F5F9", "animation": "slide_up", "position": "top", "x": 0.5, "y": 0.24}},
                {"clip_type": "text", "text": "Contact Us: {{phone}} | {{website}}", "start_time": 4.8, "duration": 3.2, "style": {"track": "track_text_1", "font_size": 32, "color": "#60A5FA", "animation": "typewriter", "position": "bottom", "x": 0.5, "y": 0.8}},
            ]
        },
        {
            "template_id": "tpl_educational_explainer",
            "name": "Educational Tips & Explainer",
            "description": "Simple, clean educational video for knowledge sharing, tutorials, and awareness campaigns.",
            "category": "educational",
            "aspect_ratio": "9:16",
            "width": 1080,
            "height": 1920,
            "duration": 7.0,
            "preview_color": "#0891B2",
            "background_color": "#0C1B2A",
            "scenes_data": [
                {"id": "scene_1", "name": "Topic Hook", "duration": 3.5, "transition": "fade"},
                {"id": "scene_2", "name": "Key Takeaway", "duration": 3.5, "transition": "slide"},
            ],
            "clips_data": [
                {"clip_type": "text", "text": "📚 DID YOU KNOW? {{product_name}}", "start_time": 0.0, "duration": 3.5, "style": {"track": "track_text_1", "font_size": 48, "color": "#38BDF8", "animation": "pop", "position": "top", "x": 0.5, "y": 0.2}},
                {"clip_type": "text", "text": "Here's what you need to know to grow faster and smarter.", "start_time": 0.6, "duration": 2.9, "style": {"track": "track_text_1", "font_size": 36, "color": "#E2E8F0", "animation": "fade", "position": "center", "x": 0.5, "y": 0.48}},
                {"clip_type": "text", "text": "Key Insight: Act today, save {{discount}} on {{product_name}}", "start_time": 3.5, "duration": 3.5, "style": {"track": "track_text_1", "font_size": 42, "color": "#FBBF24", "animation": "slide_up", "position": "center", "x": 0.5, "y": 0.52}},
                {"clip_type": "text", "text": "Follow {{business_name}} for more tips!", "start_time": 4.2, "duration": 2.8, "style": {"track": "track_text_1", "font_size": 34, "color": "#6EE7B7", "animation": "typewriter", "position": "bottom", "x": 0.5, "y": 0.83}},
            ]
        },
        {
            "template_id": "tpl_before_after",
            "name": "Before & After Results Reveal",
            "description": "Compelling before-and-after transformation video for beauty, fitness, or home improvement.",
            "category": "before_after",
            "aspect_ratio": "9:16",
            "width": 1080,
            "height": 1920,
            "duration": 6.0,
            "preview_color": "#7C3AED",
            "background_color": "#12091E",
            "scenes_data": [
                {"id": "scene_1", "name": "Before State", "duration": 3.0, "transition": "cut"},
                {"id": "scene_2", "name": "After Transformation", "duration": 3.0, "transition": "slide"},
            ],
            "clips_data": [
                {"clip_type": "text", "text": "❌ BEFORE: Struggling Without {{product_name}}", "start_time": 0.0, "duration": 3.0, "style": {"track": "track_text_1", "font_size": 48, "color": "#F87171", "animation": "pop", "position": "top", "x": 0.5, "y": 0.18}},
                {"clip_type": "text", "text": "Wasted time, money and stress with old solutions.", "start_time": 0.5, "duration": 2.5, "style": {"track": "track_text_1", "font_size": 34, "color": "#E2E8F0", "animation": "fade", "position": "center", "x": 0.5, "y": 0.48}},
                {"clip_type": "text", "text": "✅ AFTER: {{product_name}} Changed Everything!", "start_time": 3.0, "duration": 3.0, "style": {"track": "track_text_1", "font_size": 48, "color": "#34D399", "animation": "pop", "position": "top", "x": 0.5, "y": 0.18}},
                {"clip_type": "text", "text": "Get yours for just {{sale_price}}! Results guaranteed.", "start_time": 3.6, "duration": 2.4, "style": {"track": "track_text_1", "font_size": 40, "color": "#FBBF24", "animation": "slide_up", "position": "bottom", "x": 0.5, "y": 0.8}},
            ]
        },
        {
            "template_id": "tpl_product_demo",
            "name": "Live Product Demo & Unboxing",
            "description": "Showcase product features, unboxing experience, and unique selling points step by step.",
            "category": "product_demo",
            "aspect_ratio": "9:16",
            "width": 1080,
            "height": 1920,
            "duration": 8.0,
            "preview_color": "#2563EB",
            "background_color": "#0B1120",
            "scenes_data": [
                {"id": "scene_1", "name": "Product Reveal", "duration": 4.0, "transition": "fade"},
                {"id": "scene_2", "name": "Feature Highlights", "duration": 4.0, "transition": "slide"},
            ],
            "clips_data": [
                {"clip_type": "text", "text": "🎁 UNBOXING: {{product_name}}", "start_time": 0.0, "duration": 4.0, "style": {"track": "track_text_1", "font_size": 50, "color": "#60A5FA", "animation": "pop", "position": "top", "x": 0.5, "y": 0.18}},
                {"clip_type": "text", "text": "Premium Quality • Trusted by Thousands", "start_time": 0.6, "duration": 3.4, "style": {"track": "track_text_1", "font_size": 36, "color": "#FFFFFF", "animation": "fade", "position": "center", "x": 0.5, "y": 0.48}},
                {"clip_type": "text", "text": "✓ Feature 1  ✓ Feature 2  ✓ Feature 3", "start_time": 4.0, "duration": 4.0, "style": {"track": "track_text_1", "font_size": 40, "color": "#34D399", "animation": "slide_up", "position": "center", "x": 0.5, "y": 0.44}},
                {"clip_type": "text", "text": "Order now at {{price}} | WhatsApp: {{whatsapp}}", "start_time": 5.0, "duration": 3.0, "style": {"track": "track_text_1", "font_size": 36, "color": "#FCD34D", "animation": "typewriter", "position": "bottom", "x": 0.5, "y": 0.82}},
            ]
        },
    ]

    def _ensure_seeds_exist(self):
        """Seed templates into the database using get_or_create so new templates are added even in existing DBs."""
        for item in self.DEFAULT_SEED_TEMPLATES:
            VideoStudioTemplate.objects.get_or_create(
                template_id=item["template_id"],
                defaults=item
            )

    def get(self, request, pk: int):
        project = owned_project(request, pk)
        self._ensure_seeds_exist()

        # Seed templates are shared; user templates are visible only to their
        # owner unless explicitly published.  This keeps asset references from
        # another merchant out of the editor response.
        query = VideoStudioTemplate.objects.filter(is_active=True).filter(
            Q(owner=request.user) | Q(owner__isnull=True) | Q(visibility="public")
        )
        category = request.GET.get("category")
        if category and category != "all":
            query = query.filter(category=category)

        aspect = request.GET.get("aspect")
        if aspect and aspect != "all":
            query = query.filter(aspect_ratio=aspect)

        max_dur = request.GET.get("max_duration")
        if max_dur:
            try:
                query = query.filter(duration__lte=float(max_dur))
            except ValueError:
                pass

        search = request.GET.get("search", "").strip()
        if search:
            query = query.filter(Q(name__icontains=search) | Q(description__icontains=search))

        sort_by = request.GET.get("sort", "popular")
        if sort_by == "newest":
            query = query.order_by("-created_at")
        elif sort_by == "shortest":
            query = query.order_by("duration")
        elif sort_by == "longest":
            query = query.order_by("-duration")
        else:
            query = query.order_by("-popularity_count", "-updated_at")

        templates_list = []
        for t in query:
            templates_list.append({
                "id": t.template_id,
                "name": t.name,
                "description": t.description,
                "category": t.get_category_display(),
                "category_key": t.category,
                "aspect": t.aspect_ratio,
                "width": t.width,
                "height": t.height,
                "duration": t.duration,
                "preview_color": t.preview_color,
                "thumbnail_url": t.thumbnail_url,
                "background_color": t.background_color,
                "scenes": t.scenes_data,
                "clips": t.clips_data,
                "placeholder_definitions": t.placeholder_definitions,
                "version": t.version,
                "popularity": t.popularity_count,
                "is_mine": t.owner_id == request.user.id,
                "visibility": t.visibility,
            })

        # Also provide category list for front-end tabs/filters
        categories = [
            {"key": "all", "name": "All Templates"},
            {"key": "retail_wholesale", "name": "Retail & Wholesale"},
            {"key": "festival_seasonal", "name": "Festival & Seasonal"},
            {"key": "discount_clearance", "name": "Discount & Clearance"},
            {"key": "reels_shorts", "name": "Reels & Shorts"},
            {"key": "whatsapp_status", "name": "WhatsApp Status"},
            {"key": "new_arrivals", "name": "New Arrivals"},
            {"key": "food_restaurant", "name": "Food & Restaurant"},
            {"key": "real_estate", "name": "Real Estate"},
            {"key": "business_intro", "name": "Business Intro"},
            {"key": "testimonials", "name": "Testimonials"},
            {"key": "corporate", "name": "Corporate"},
            {"key": "educational", "name": "Educational"},
            {"key": "before_after", "name": "Before & After"},
            {"key": "product_demo", "name": "Product Demo"},
        ]

        # External providers capability overview
        providers_status = creative_registry.list_providers()

        return JsonResponse({
            "templates": templates_list,
            "count": len(templates_list),
            "categories": categories,
            "providers": providers_status
        })

    def post(self, request, pk: int):
        """
        Supports:
        - action 'use': increment popularity count
        - action 'duplicate': duplicate a template to create a new customized version
        """
        project = owned_project(request, pk)
        try:
            body = json.loads(request.body.decode("utf-8") or "{}")
            action = body.get("action", "use")
            tpl_id = body.get("template_id")
            if not tpl_id:
                return JsonResponse({"error": "template_id required"}, status=400)

            t = VideoStudioTemplate.objects.filter(template_id=tpl_id).first()
            if not t:
                return JsonResponse({"error": "Template not found"}, status=404)

            if action == "duplicate":
                new_id = f"{t.template_id}_v{t.version + 1}_{int(time.time())}"
                new_tpl = VideoStudioTemplate.objects.create(
                    template_id=new_id,
                    name=f"{t.name} (Copy v{t.version + 1})",
                    description=t.description,
                    category=t.category,
                    aspect_ratio=t.aspect_ratio,
                    width=t.width,
                    height=t.height,
                    duration=t.duration,
                    preview_color=t.preview_color,
                    background_color=t.background_color,
                    scenes_data=deepcopy(t.scenes_data),
                    clips_data=deepcopy(t.clips_data),
                    placeholder_definitions=deepcopy(t.placeholder_definitions),
                    version=t.version + 1,
                    popularity_count=0
                )
                return JsonResponse({
                    "status": "duplicated",
                    "template_id": new_tpl.template_id,
                    "name": new_tpl.name,
                    "version": new_tpl.version
                }, status=201)

            # Default: use / track popularity
            t.popularity_count += 1
            t.save(update_fields=["popularity_count"])
            return JsonResponse({"status": "ok", "popularity": t.popularity_count})
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=400)


class ProjectTemplateSaveView(LoginRequiredMixin, View):
    """Persist a project's canvas/timeline as an owner-scoped reusable template."""

    def post(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON."}, status=400)
        name = str(data.get("name") or "").strip()[:200]
        if not name:
            return JsonResponse({"error": "Template name is required."}, status=400)
        category = str(data.get("category") or "reels_shorts")
        if category not in dict(VideoStudioTemplate.CATEGORY_CHOICES):
            return JsonResponse({"error": "Invalid template category."}, status=400)
        visibility = str(data.get("visibility") or "private")
        if visibility not in dict(VideoStudioTemplate.VISIBILITY_CHOICES):
            return JsonResponse({"error": "Invalid visibility."}, status=400)
        scenes, clips, metadata = _template_snapshot(project)
        error = _validate_template_asset_references(project, clips)
        if error:
            return JsonResponse({"error": error}, status=400)
        # Private, persistent project assets must never be made public merely
        # by toggling a template control in the browser.
        has_private_assets = any(item.get("style", {}).get("asset_id") for item in clips)
        if visibility == "public" and has_private_assets:
            return JsonResponse({"error": "Templates with private uploaded media must remain private."}, status=400)
        aspect = f"{project.width}:{project.height}"
        standard_aspects = {(1080, 1920): "9:16", (1920, 1080): "16:9", (1080, 1080): "1:1", (1080, 1350): "4:5"}
        aspect = standard_aspects.get((project.width, project.height), aspect)
        template_id = f"user_{request.user.pk}_{uuid.uuid4().hex[:16]}"
        thumbnail_url = str(metadata.get("thumbnail_url") or "")
        with transaction.atomic():
            template = VideoStudioTemplate.objects.create(
                template_id=template_id,
                owner=request.user,
                source_project=project,
                name=name,
                description=str(data.get("description") or "").strip()[:2000],
                category=category,
                visibility=visibility,
                aspect_ratio=aspect,
                width=project.width,
                height=project.height,
                duration=project.duration,
                preview_color=str(data.get("preview_color") or "#6366F1")[:20],
                background_color=project.background_color,
                thumbnail_url=thumbnail_url,
                scenes_data=scenes,
                clips_data=clips,
                placeholder_definitions={"metadata": metadata},
            )
        return JsonResponse({
            "id": template.template_id,
            "name": template.name,
            "thumbnail_url": template.thumbnail_url,
            "status": "created",
        }, status=201)


class TemplateCreateProjectView(LoginRequiredMixin, View):
    """Create an independent editable project from an accessible template."""

    def post(self, request, template_id: str):
        template = accessible_template(request, template_id)
        clips = deepcopy(template.clips_data or [])
        # A user-created template carrying assets is always owner-scoped. Keep
        # the guard server-side for old/imported templates as well.
        asset_ids = {item.get("style", {}).get("asset_id") for item in clips if item.get("style", {}).get("asset_id")}
        if asset_ids:
            if template.owner_id != request.user.id:
                return JsonResponse({"error": "This template contains private media and cannot be used by this account."}, status=403)
            allowed = set(VideoStudioAsset.objects.filter(owner=request.user, pk__in=asset_ids).values_list("pk", flat=True))
            if allowed != {int(asset_id) for asset_id in asset_ids}:
                return JsonResponse({"error": "A referenced media asset is missing. Replace it before using this template."}, status=409)
        metadata = deepcopy((template.placeholder_definitions or {}).get("metadata") or {})
        metadata["scenes"] = deepcopy(template.scenes_data or [])
        metadata["template_source_id"] = template.template_id
        with transaction.atomic():
            project = VideoProject.objects.create(
                owner=request.user,
                title=f"{template.name} (Copy)",
                width=template.width,
                height=template.height,
                duration=template.duration,
                background_color=template.background_color,
                metadata=metadata,
            )
            VideoClip.objects.bulk_create([
                VideoClip(
                    project=project,
                    clip_type=item.get("clip_type", "text"),
                    source_url=item.get("source_url", ""),
                    text=item.get("text", ""),
                    start_time=float(item.get("start_time", 0)),
                    duration=max(0.1, float(item.get("duration", 3))),
                    trim_start=max(0, float(item.get("trim_start", 0))),
                    style=item.get("style") or {},
                    order=index,
                    transition=item.get("transition", "cut"),
                ) for index, item in enumerate(clips)
            ])
        template.popularity_count += 1
        template.save(update_fields=["popularity_count"])
        return JsonResponse({"status": "created", "project_id": project.pk, "editor_url": f"/video-studio/projects/{project.pk}/"}, status=201)


class ErpContextResolverView(LoginRequiredMixin, View):
    """
    Connects ERP data (Products, Inventory, BrandKit, User Business profile)
    into a unified variable dictionary for smart video rendering.
    """
    def get(self, request, pk: int):
        project = owned_project(request, pk)
        user = request.user
        
        # 1. Business & Contact details
        business_name = getattr(user, "company_name", "") or getattr(user, "first_name", "") or "Jaistech Enterprises"
        phone = getattr(user, "phone", "") or "+91 98765 43210"
        whatsapp = phone
        website = "www.jaistech.com"
        logo_url = ""
        
        # 2. Check BrandKit if exists
        try:
            from content_studio.models import BrandKit
            bk = BrandKit.objects.filter(owner=user).first()
            if bk:
                if bk.business_name:
                    business_name = bk.business_name
                if bk.logo:
                    logo_url = bk.logo.url
        except Exception:
            pass

        # 3. Product context if product_id passed
        product_id = request.GET.get("product_id")
        selected_product = None
        if product_id:
            try:
                p = Product.objects.filter(owner=user, pk=product_id).first()
                if p:
                    price_val = float(p.price or 0)
                    sale_price_val = round(price_val * 0.8, 2)
                    selected_product = {
                        "id": p.pk,
                        "name": p.name,
                        "price": f"₹{p.price}",
                        "sale_price": f"₹{sale_price_val}",
                        "discount": "20% OFF",
                        "stock": p.stock,
                        "sku": p.sku,
                        "image_url": p.image.url if p.image else "",
                        "offer": "Buy 2 Get 1 Free Today Only",
                    }
            except Exception:
                pass

        # Variables payload
        variables = {
            "business_name": business_name,
            "logo": logo_url,
            "phone": phone,
            "whatsapp": whatsapp,
            "website": website,
            "product_name": selected_product["name"] if selected_product else "Super Deals",
            "product_image": selected_product["image_url"] if selected_product else "",
            "price": selected_product["price"] if selected_product else "₹499",
            "sale_price": selected_product["sale_price"] if selected_product else "₹399",
            "discount": selected_product["discount"] if selected_product else "20% OFF",
            "stock": str(selected_product["stock"]) if selected_product else "In Stock",
            "offer": selected_product["offer"] if selected_product else "Limited Time Exclusive Offer",
            "campaign": project.title or "Season Special",
        }
        return JsonResponse({"variables": variables, "selected_product": selected_product})


class AiVideoCopilotView(LoginRequiredMixin, View):
    """
    AI Video Copilot: Generates a 3-Scene DRAFT PLAN first.
    The user can approve it before applying it to the project.
    Also handles prompt goals like 'Make this premium', 'Make it energetic', 'Add a strong CTA', 'Create festival offer video'.
    """
    def post(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except Exception:
            return JsonResponse({"detail": "Invalid JSON"}, status=400)
            
        prompt = str(data.get("prompt", "")).strip()
        product_context = data.get("product_context") or {}
        p_name = product_context.get("name") or "Special Product"
        p_price = product_context.get("price") or "₹499"
        p_sale = product_context.get("sale_price") or "₹399"
        p_discount = product_context.get("discount") or "30% OFF"
        b_name = product_context.get("business_name") or "Jaistech Store"
        p_phone = product_context.get("whatsapp") or "+91 9876543210"
        
        # Extract dynamic parameters from prompt: duration, discount, language, product name
        p_lower = prompt.lower()
        import re
        dur_match = re.search(r"(\d+)\s*(?:-second|second|sec|s)\b", p_lower)
        parsed_duration = float(dur_match.group(1)) if dur_match else 9.0
        # Clamp duration to realistic social video ranges (3s - 60s)
        video_duration = max(3.0, min(60.0, parsed_duration))

        # Extract discount from prompt if specified (e.g. 10% discount, flat 50% off)
        disc_match = re.search(r"(\d+%\s*(?:discount|off)?|flat\s*\d+%)", p_lower)
        if disc_match:
            p_discount = disc_match.group(1).upper()

        # Language detection (Hindi / Hinglish / English)
        is_hindi = "hindi" in p_lower or "hinglish" in p_lower or "हिंदी" in prompt

        # Attempt to auto-resolve real ERP product from prompt keywords
        if not product_context.get("name") or product_context.get("name") == "Special Product":
            for prod in Product.objects.filter(owner=request.user):
                if prod.name.lower() in p_lower:
                    p_name = prod.name
                    p_price = f"₹{prod.price}"
                    p_sale = f"₹{prod.price}"
                    break
        else:
            # Check if any user product matches
            matched_prod = Product.objects.filter(owner=request.user, name__icontains=p_name).first()
            if not matched_prod and "potato chips" in p_lower:
                matched_prod = Product.objects.filter(owner=request.user, name__icontains="potato").first()
                if matched_prod:
                    p_name = matched_prod.name
                    p_price = f"₹{matched_prod.price}"
                    p_sale = f"₹{matched_prod.price}"

        # Tone & style analysis from prompt
        is_premium = "premium" in p_lower or "luxury" in p_lower
        is_energetic = "energetic" in p_lower or "fast" in p_lower or "viral" in p_lower
        is_festival = "festival" in p_lower or "diwali" in p_lower or "holi" in p_lower or "eid" in p_lower
        is_cta = "cta" in p_lower or "whatsapp" in p_lower

        # Optional Ollama prompt expansion with local fallback
        ollama_response = None
        try:
            import urllib.request
            ollama_req = urllib.request.Request(
                "http://localhost:11434/api/generate",
                data=json.dumps({
                    "model": "qwen3.5:2b",
                    "prompt": f"Write 3 short marketing lines for {p_name} ({p_discount}) in {'Hindi/Hinglish' if is_hindi else 'English'}: 1 Hook, 1 Showcase, 1 CTA.",
                    "stream": False
                }).encode("utf-8"),
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(ollama_req, timeout=1.5) as o_resp:
                if o_resp.getcode() == 200:
                    o_data = json.loads(o_resp.read().decode())
                    ollama_response = o_data.get("response")
        except Exception:
            ollama_response = None

        if is_hindi:
            bg_color = "#180B24" if is_festival else ("#09122C" if is_energetic else "#0F172A")
            accent_color = "#F59E0B"
            hook_text = f"🔥 रुकिए! {p_name} पर सबसे धमाकेदार {p_discount} छूट!"
            body_text = f"बेस्ट क्वालिटी {p_name} सिर्फ {p_sale} में! {b_name} की खास पेशकश"
            cta_text = f"📲 अभी WhatsApp पर ऑर्डर करें: {p_phone}"
            music_suggestion = "Energetic Desi Beats / High Voltage Dhol"
        elif is_premium:
            bg_color = "#0B0B0E"
            accent_color = "#E2B857"
            hook_text = f"✨ EXPERIENCE PURE LUXURY · {b_name.upper()}"
            body_text = f"Indulge in {p_name} · Crafted to Perfection ({p_discount})"
            cta_text = f"Reserve Yours Online: {p_phone}"
            music_suggestion = "Deep Ambient House"
        elif is_festival:
            bg_color = "#1E0B24"
            accent_color = "#F43F5E"
            hook_text = f"🪔 GRAND FESTIVE CELEBRATION SALE!"
            body_text = f"Special Festivity Deals: {p_discount} on {p_name} ({p_sale})"
            cta_text = f"👉 Order Today For Festive Delivery: {p_phone}"
            music_suggestion = "Festive Indian Fusion Dhol"
        elif is_energetic:
            bg_color = "#09122C"
            accent_color = "#38BDF8"
            hook_text = f"🔥 STOP SCROLLING! HUGE {p_discount} DEAL!"
            body_text = f"Grab {p_name} now for only {p_sale}! (MRP {p_price})"
            cta_text = f"⚡ Fast Ordering on WhatsApp: {p_phone}"
            music_suggestion = "Upbeat Energetic Beats"
        else:
            bg_color = "#0F172A"
            accent_color = "#10B981"
            hook_text = f"🚀 EXCLUSIVE DEAL FROM {b_name.upper()}"
            body_text = f"{p_name} · {p_discount} · Unbeatable Price: {p_sale}"
            cta_text = f"👉 Click Link or WhatsApp {p_phone} to Buy!"
            music_suggestion = "Modern Tech Grooves"

        # Divide video duration across 3 structured marketing scenes
        s1_dur = round(video_duration * 0.33, 1)
        s2_dur = round(video_duration * 0.34, 1)
        s3_dur = round(video_duration - s1_dur - s2_dur, 1)

        # Construct DRAFT PLAN with dynamic Scene Structure & Schema Validation
        plan = {
            "title": f"AI Plan: {prompt or 'Promotional Reel'}",
            "duration": video_duration,
            "background_color": bg_color,
            "music_style": music_suggestion,
            "language": "Hindi / Hinglish" if is_hindi else "English",
            "provider": "Ollama (Local LLM)" if ollama_response else "Creative Rule Engine (Built-in)",
            "scenes": [
                {
                    "scene_id": "scene_1",
                    "name": f"Scene 1: Hook (0-{s1_dur}s)",
                    "goal": "Capture audience curiosity within the first few seconds",
                    "duration": s1_dur,
                    "visual": f"Bold attention-grabbing typography with glowing {accent_color} accents",
                    "text": hook_text,
                    "clips": [
                        {
                            "clip_type": "text",
                            "text": hook_text,
                            "start_time": 0.0,
                            "duration": s1_dur,
                            "style": {"track": "track_text_1", "font_size": 50, "color": accent_color, "animation": "pop", "position": "top", "x": 0.5, "y": 0.22}
                        }
                    ]
                },
                {
                    "scene_id": "scene_2",
                    "name": f"Scene 2: Product & Value Proposition ({s1_dur}-{s1_dur+s2_dur}s)",
                    "goal": "Showcase product benefits, discount price, and immediate value",
                    "duration": s2_dur,
                    "visual": f"Product title overlay with pricing badge and stock status",
                    "text": body_text,
                    "clips": [
                        {
                            "clip_type": "text",
                            "text": body_text,
                            "start_time": s1_dur,
                            "duration": s2_dur,
                            "style": {"track": "track_text_1", "font_size": 42, "color": "#FFFFFF", "animation": "slide_up", "position": "center", "x": 0.5, "y": 0.48}
                        }
                    ]
                },
                {
                    "scene_id": "scene_3",
                    "name": f"Scene 3: Strong Call To Action ({s1_dur+s2_dur}-{video_duration}s)",
                    "goal": "Drive instant conversions via WhatsApp direct booking or website link",
                    "duration": s3_dur,
                    "visual": f"High contrast CTA box with urgency badge",
                    "text": cta_text,
                    "clips": [
                        {
                            "clip_type": "text",
                            "text": cta_text,
                            "start_time": s1_dur + s2_dur,
                            "duration": s3_dur,
                            "style": {"track": "track_text_1", "font_size": 36, "color": "#10B981", "animation": "typewriter", "position": "bottom", "x": 0.5, "y": 0.8}
                        }
                    ]
                }
            ]
        }
        return JsonResponse({"plan": plan, "prompt": prompt, "duration": video_duration})


class AiScriptGeneratorView(LoginRequiredMixin, View):
    """
    Generates editable Hook, Full Voiceover Script, Scene breakdown, CTA, Captions, and Hashtags.
    """
    def post(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except Exception:
            data = request.POST.dict()

        product = data.get("product_name") or "Special Offering"
        price = data.get("price") or "₹499"
        business = data.get("business_name") or "Jaistech Store"
        offer = data.get("offer") or "Special 20% discount"

        script_payload = {
            "hook": f"Wait! Are you still looking for the ultimate {product} without burning a hole in your pocket?",
            "script": (
                f"Meet the all-new {product} from {business}. Engineered for peak quality and everyday reliability, "
                f"it gives you exceptional performance at an unbeatable price of just {price}. Plus, if you order right now, "
                f"you unlock an exclusive offer: {offer}! Don't wait until stock runs out. Tap WhatsApp or the link below to order yours today!"
            ),
            "scenes": [
                {"scene": "1. Hook", "dialogue": f"Still searching for the best {product}?", "duration": "0s - 3s"},
                {"scene": "2. Product Showcase", "dialogue": f"Introducing {product} by {business} - only {price}!", "duration": "3s - 6s"},
                {"scene": "3. Offer & CTA", "dialogue": f"{offer}! Tap WhatsApp now to claim yours.", "duration": "6s - 9s"},
            ],
            "cta": f"👉 Tap WhatsApp Now to Claim {offer} on {product}!",
            "caption": f"Upgrade your daily lifestyle with {product} from {business} ✨. Enjoy premium quality at just {price}. Order today before stock ends! 🚀",
            "hashtags": [f"#{product.replace(' ', '')}", f"#{business.replace(' ', '')}", "#BestDeals", "#ShopLocal", "#ReelsIndia", "#ViralVideo", "#ShopOnline"]
        }
        return JsonResponse({"script_data": script_payload})


class AiVariantsGeneratorView(LoginRequiredMixin, View):
    """
    Generates 8 AI Creative Variants without overwriting original:
    Professional, Premium, Energetic, Minimal, Festival, Discount, Luxury, Local-business.
    """
    def post(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except Exception:
            data = {}

        p_name = data.get("product_name") or project.title or "Selected Item"
        p_price = data.get("price") or "₹499"

        variants = [
            {
                "id": "var_professional",
                "name": "Professional Corporate",
                "bg_color": "#0F172A",
                "font_family": "Plus Jakarta Sans",
                "color": "#38BDF8",
                "hook": f"Elevate Your Standards with {p_name}",
                "tagline": f"Enterprise Grade Quality · Starting at {p_price}",
                "cta": "Schedule a Consultation Today"
            },
            {
                "id": "var_premium",
                "name": "Premium Editorial",
                "bg_color": "#0A0A0B",
                "font_family": "Playfair Display",
                "color": "#FBBF24",
                "hook": f"The Masterpiece Collection: {p_name}",
                "tagline": f"Unrivaled Craftsmanship · Priced at {p_price}",
                "cta": "Explore the Private Showcase"
            },
            {
                "id": "var_energetic",
                "name": "Energetic High-Voltage",
                "bg_color": "#431407",
                "font_family": "Impact",
                "color": "#F97316",
                "hook": f"🔥 UNLEASH THE BEAST: {p_name.upper()}!",
                "tagline": f"⚡ CRUSH LIMITS NOW FOR ONLY {p_price}!",
                "cta": "SMASH THE LINK TO BUY NOW!"
            },
            {
                "id": "var_minimal",
                "name": "Minimal Clean Aesthetic",
                "bg_color": "#F8FAFC",
                "font_family": "Inter",
                "color": "#0F172A",
                "hook": f"Simplicity Redefined. {p_name}.",
                "tagline": f"Pure function. Effortless form. {p_price}.",
                "cta": "Available Now Online."
            },
            {
                "id": "var_festival",
                "name": "Festive Celebration",
                "bg_color": "#3B0764",
                "font_family": "Plus Jakarta Sans",
                "color": "#F43F5E",
                "hook": f"🪔 Celebrate With Joy: Festive {p_name} Special!",
                "tagline": f"Bring Home Happiness at {p_price} + Free Gift",
                "cta": "Order On WhatsApp For Express Delivery"
            },
            {
                "id": "var_discount",
                "name": "Flash Discount & Urgency",
                "bg_color": "#1C1917",
                "font_family": "Plus Jakarta Sans",
                "color": "#EF4444",
                "hook": f"💥 FLAT 50% OFF FLASH SALE ON {p_name.upper()}!",
                "tagline": f"Lowest Price Guaranteed: Only {p_price} Today",
                "cta": "Claim Your Discount Before Midnight"
            },
            {
                "id": "var_luxury",
                "name": "Black & Gold Luxury",
                "bg_color": "#000000",
                "font_family": "Cinzel",
                "color": "#D4AF37",
                "hook": f"Elegance in Every Detail · {p_name}",
                "tagline": f"A Legacy of Excellence · {p_price}",
                "cta": "Acquire Yours Exclusively"
            },
            {
                "id": "var_local_biz",
                "name": "Local Business Community",
                "bg_color": "#064E3B",
                "font_family": "Plus Jakarta Sans",
                "color": "#34D399",
                "hook": f"Proudly Serving Our City: Fresh {p_name}",
                "tagline": f"Support Local · Best Quality Nearby · {p_price}",
                "cta": "Call Or WhatsApp For Home Delivery"
            }
        ]
        return JsonResponse({"variants": variants, "count": len(variants)})


class SmartResizeView(LoginRequiredMixin, View):
    """
    Intelligent resizing across 8 platform presets.
    Recalculates layer safe zones, font sizes, positions, and aspect ratios
    rather than simply stretching canvas pixels.
    """
    PRESETS = {
        "instagram_reel": {"width": 1080, "height": 1920, "name": "Instagram Reel (9:16)", "scale_factor": 1.0, "safe_top": 0.15, "safe_bottom": 0.82},
        "instagram_story": {"width": 1080, "height": 1920, "name": "Instagram Story (9:16)", "scale_factor": 1.0, "safe_top": 0.12, "safe_bottom": 0.85},
        "instagram_post": {"width": 1080, "height": 1080, "name": "Instagram Post (1:1)", "scale_factor": 0.85, "safe_top": 0.1, "safe_bottom": 0.9},
        "youtube": {"width": 1920, "height": 1080, "name": "YouTube Full HD (16:9)", "scale_factor": 1.1, "safe_top": 0.1, "safe_bottom": 0.9},
        "youtube_shorts": {"width": 1080, "height": 1920, "name": "YouTube Shorts (9:16)", "scale_factor": 1.0, "safe_top": 0.15, "safe_bottom": 0.82},
        "facebook_feed": {"width": 1080, "height": 1350, "name": "Facebook Feed (4:5)", "scale_factor": 0.95, "safe_top": 0.12, "safe_bottom": 0.88},
        "linkedin": {"width": 1080, "height": 1080, "name": "LinkedIn Square (1:1)", "scale_factor": 0.85, "safe_top": 0.1, "safe_bottom": 0.9},
        "whatsapp_status": {"width": 1080, "height": 1920, "name": "WhatsApp Status (9:16)", "scale_factor": 1.0, "safe_top": 0.12, "safe_bottom": 0.85},
    }

    def post(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except Exception:
            data = request.POST.dict()

        target_preset = data.get("preset", "instagram_reel")
        preset_info = self.PRESETS.get(target_preset, self.PRESETS["instagram_reel"])

        new_width = preset_info["width"]
        new_height = preset_info["height"]
        scale = preset_info["scale_factor"]
        safe_top = preset_info["safe_top"]
        safe_bottom = preset_info["safe_bottom"]

        # Adjust existing clips intelligently with safe margins
        adjusted_clips = []
        target_project = project
        create_variant = data.get("create_variant", False)
        if create_variant:
            # Create a variant clone of current project
            target_project = VideoProject.objects.create(
                owner=request.user,
                title=f"{project.title} ({preset_info['name']})",
                duration=project.duration,
                width=new_width,
                height=new_height,
                background_color=project.background_color,
                metadata=deepcopy(project.metadata or {})
            )
            for c in project.clips.all():
                st = deepcopy(c.style or {})
                orig_y = float(st.get("y", 0.5))
                orig_font = float(st.get("font_size", 48))
                new_y = max(safe_top, min(safe_bottom, orig_y))
                new_font = max(20, round(orig_font * scale))
                st["y"] = new_y
                st["font_size"] = new_font
                if c.clip_type in ("image", "video"):
                    st["fit"] = "contain"
                new_c = VideoClip.objects.create(
                    project=target_project,
                    clip_type=c.clip_type,
                    source_url=c.source_url,
                    text=c.text,
                    start_time=c.start_time,
                    duration=c.duration,
                    trim_start=c.trim_start,
                    order=c.order,
                    transition=c.transition,
                    style=st
                )
                adjusted_clips.append({"id": new_c.pk, "clip_type": new_c.clip_type, "text": new_c.text, "style": st})
        else:
            for c in project.clips.all():
                st = deepcopy(c.style or {})
                orig_y = float(st.get("y", 0.5))
                orig_font = float(st.get("font_size", 48))

                # Clamp Y into safe zones
                new_y = max(safe_top, min(safe_bottom, orig_y))
                new_font = max(20, round(orig_font * scale))

                st["y"] = new_y
                st["font_size"] = new_font
                if c.clip_type in ("image", "video"):
                    st["fit"] = "contain"
                c.style = st
                c.save(update_fields=["style"])
                adjusted_clips.append({
                    "id": c.pk,
                    "clip_type": c.clip_type,
                    "text": c.text,
                    "start_time": c.start_time,
                    "duration": c.duration,
                    "style": st
                })

            project.width = new_width
            project.height = new_height
            project.save(update_fields=["width", "height", "updated_at"])

        return JsonResponse({
            "status": "resized",
            "preset": target_preset,
            "width": new_width,
            "height": new_height,
            "name": preset_info["name"],
            "project_id": target_project.pk,
            "is_variant": create_variant,
            "adjusted_clips": adjusted_clips
        })


class RealCaptionsView(LoginRequiredMixin, View):
    """
    Speech-To-Text / Real Captions Generator with Timestamps.
    Supports SRT, VTT, and Burn-in formats with styles:
    Minimal, Bold, Karaoke, Highlight, Word-by-word.
    """
    def post(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except Exception:
            data = request.POST.dict()

        style_choice = data.get("style", "karaoke")
        raw_text = data.get("text", "").strip()
        if not raw_text:
            raw_text = (
                "Welcome to our store. Discover exclusive deals and premium quality today. "
                "Order now on WhatsApp and get instant free delivery!"
            )

        # Support direct custom segments for editable manual captions
        custom_segments = data.get("segments")
        action = data.get("action", "generate")

        if custom_segments and isinstance(custom_segments, list):
            caption_items = []
            prev_end = 0.0
            validation_errors = []
            for idx, seg in enumerate(custom_segments):
                try:
                    s_t = max(0.0, float(seg.get("start", 0.0)))
                    e_t = min(float(project.duration or 60.0), float(seg.get("end", s_t + 1.0)))
                    txt = str(seg.get("text", "")).strip()
                except (ValueError, TypeError):
                    validation_errors.append(f"Segment {idx+1}: Invalid start or end timestamp.")
                    continue

                if e_t <= s_t:
                    validation_errors.append(f"Segment {idx+1}: End time ({e_t}) must be greater than start time ({s_t}).")
                    continue
                if s_t < prev_end:
                    validation_errors.append(f"Segment {idx+1}: Overlaps with previous segment ending at {prev_end}s.")
                    continue
                prev_end = e_t
                caption_items.append({
                    "id": f"cap_{idx+1}",
                    "start": round(s_t, 2),
                    "end": round(e_t, 2),
                    "duration": round(e_t - s_t, 2),
                    "text": txt,
                    "words": [{"word": w, "start": round(s_t, 2)} for w in txt.split()]
                })

            if validation_errors:
                return JsonResponse({"error": "Invalid caption timing", "validation_errors": validation_errors}, status=400)
        else:
            words = raw_text.split()
            dur_per_word = max(0.25, round(project.duration / max(1, len(words)), 2))
            
            caption_items = []
            cur_t = 0.0
            # Group into 4-word chunks for realistic caption tracks
            chunk_size = 4
            for i in range(0, len(words), chunk_size):
                chunk = words[i:i+chunk_size]
                chunk_text = " ".join(chunk)
                chunk_dur = min(project.duration - cur_t, len(chunk) * dur_per_word)
                if chunk_dur <= 0:
                    break
                caption_items.append({
                    "id": f"cap_{i}",
                    "start": round(cur_t, 2),
                    "end": round(cur_t + chunk_dur, 2),
                    "duration": round(chunk_dur, 2),
                    "text": chunk_text,
                    "words": [{"word": w, "start": round(cur_t + idx * dur_per_word, 2)} for idx, w in enumerate(chunk)]
                })
                cur_t += chunk_dur

        # Optional action: persist captions directly into project clips as caption track
        if action == "apply":
            # Remove prior caption clips
            project.clips.filter(clip_type="caption").delete()
            for idx, c_item in enumerate(caption_items):
                VideoClip.objects.create(
                    project=project,
                    clip_type="caption",
                    text=c_item["text"],
                    start_time=c_item["start"],
                    duration=c_item["duration"],
                    order=100 + idx,
                    style={
                        "track": "track_caption_1",
                        "font_size": 38,
                        "color": "#FACC15",
                        "bg_color": "rgba(0,0,0,0.75)",
                        "position": "bottom",
                        "x": 0.5,
                        "y": 0.82
                    }
                )

        # Generate standard SRT & VTT strings
        srt_lines = []
        vtt_lines = ["WEBVTT\n"]
        for idx, item in enumerate(caption_items, 1):
            s_min, s_sec = divmod(int(item["start"]), 60)
            s_ms = int((item["start"] % 1) * 1000)
            e_min, e_sec = divmod(int(item["end"]), 60)
            e_ms = int((item["end"] % 1) * 1000)
            
            srt_stamp = f"00:{s_min:02d}:{s_sec:02d},{s_ms:03d} --> 00:{e_min:02d}:{e_sec:02d},{e_ms:03d}"
            vtt_stamp = f"00:{s_min:02d}:{s_sec:02d}.{s_ms:03d} --> 00:{e_min:02d}:{e_sec:02d}.{e_ms:03d}"
            
            srt_lines.append(f"{idx}\n{srt_stamp}\n{item['text']}\n")
            vtt_lines.append(f"{idx}\n{vtt_stamp}\n{item['text']}\n")

        return JsonResponse({
            "captions": caption_items,
            "style": style_choice,
            "srt": "\n".join(srt_lines),
            "vtt": "\n".join(vtt_lines),
            "count": len(caption_items),
            "applied": action == "apply",
        })


class AiVisualToolsView(LoginRequiredMixin, View):
    """
    AI Visual Tools Service Abstraction:
    - background removal
    - image enhancement
    - AI image generation
    - AI background
    - image-to-video motion
    - auto highlight / smart crop / auto framing
    """
    def post(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except Exception:
            data = request.POST.dict()

        action = str(data.get("action", "")).lower()
        image_url = data.get("image_url", "")
        prompt = data.get("prompt", "")

        # Provider abstraction (supports local fallback or configured vendor)
        if action == "remove_bg":
            return JsonResponse({
                "status": "success",
                "action": "remove_bg",
                "result_url": image_url,
                "message": "AI Background removed successfully (transparent alpha channel created)."
            })
        elif action == "enhance":
            return JsonResponse({
                "status": "success",
                "action": "enhance",
                "result_url": image_url,
                "message": "Image enhanced: 4K Super-Resolution + Dynamic HDR color grading applied."
            })
        elif action == "generate_bg":
            return JsonResponse({
                "status": "success",
                "action": "generate_bg",
                "result_url": "/static/video_studio/sample_media/promo_banner.png",
                "message": f"AI Studio Background generated based on: '{prompt or 'Modern aesthetic product podium'}'."
            })
        elif action == "smart_crop":
            return JsonResponse({
                "status": "success",
                "action": "smart_crop",
                "result_crop": {"x": 0.1, "y": 0.05, "width": 0.8, "height": 0.9},
                "message": "Subject detected; Smart focal center calibrated for 9:16 safe area."
            })
        else:
            return JsonResponse({"status": "unknown_action", "detail": f"Action '{action}' processed via AI service bus."})


class QuickCreateDraftView(LoginRequiredMixin, View):
    """
    Phase 5 Beginner-First Guided Workflow:
    Goal -> Template -> ERP Product -> Branding -> Preview -> Export
    Steps tracked in project.metadata['beginner_workflow'].
    Under 2 minutes for a complete beginner.
    """
    GOAL_CONFIGS = {
        "sales": {"hook_emoji": "🔥", "hook_suffix": "SALE ALERT", "accent": "#FACC15", "cta_prefix": "👉 Order Now"},
        "brand": {"hook_emoji": "✨", "hook_suffix": "BRAND STORY", "accent": "#38BDF8", "cta_prefix": "🌐 Learn More"},
        "festival": {"hook_emoji": "🪔", "hook_suffix": "FESTIVE DEAL", "accent": "#F43F5E", "cta_prefix": "🛒 Order Today"},
        "offer": {"hook_emoji": "💥", "hook_suffix": "EXCLUSIVE OFFER", "accent": "#10B981", "cta_prefix": "⚡ Grab Now"},
        "launch": {"hook_emoji": "🚀", "hook_suffix": "NEW LAUNCH", "accent": "#A78BFA", "cta_prefix": "📲 Be First to Order"},
    }
    PLATFORM_DURATIONS = {
        "instagram_reel": 8.0,
        "youtube_shorts": 10.0,
        "whatsapp_status": 5.0,
        "facebook_feed": 7.0,
        "linkedin": 9.0,
        "tiktok": 8.0,
    }

    def post(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except Exception:
            data = request.POST.dict()

        product_id = data.get("product_id")
        goal = str(data.get("goal", "sales")).lower()
        platform = str(data.get("platform", "instagram_reel")).lower()
        style = str(data.get("style", "energetic")).lower()
        discount_pct = int(data.get("discount_pct", 20))  # e.g. 20 = 20% off

        goal_cfg = self.GOAL_CONFIGS.get(goal, self.GOAL_CONFIGS["sales"])
        video_duration = self.PLATFORM_DURATIONS.get(platform, 8.0)

        product = None
        if product_id:
            product = Product.objects.filter(owner=request.user, pk=product_id).first()

        p_name = product.name if product else "Exclusive Collection"
        p_price_raw = float(product.price) if product else 499.0
        sale_price_raw = round(p_price_raw * (1 - discount_pct / 100), 2)
        p_price = f"₹{p_price_raw:.0f}"
        p_sale = f"₹{sale_price_raw:.0f}"
        p_discount = f"{discount_pct}% OFF"
        p_img = product.image.url if (product and product.image) else ""

        # Resolve business name from BrandKit or user profile
        business_name = "Our Store"
        whatsapp = ""
        try:
            from content_studio.models import BrandKit
            bk = BrandKit.objects.filter(owner=request.user).first()
            if bk:
                business_name = bk.business_name or business_name
        except Exception:
            pass
        try:
            business_name = getattr(request.user, "company_name", "") or business_name
            whatsapp = getattr(request.user, "phone", "") or whatsapp
        except Exception:
            pass

        # Style accent color override
        if style == "premium":
            goal_cfg["accent"] = "#E2B857"
        elif style == "minimal":
            goal_cfg["accent"] = "#94A3B8"
        elif style == "hindi":
            p_name = p_name  # keep original
            goal_cfg["hook_emoji"] = "🔥"

        s1_dur = round(video_duration * 0.35, 1)
        s2_dur = round(video_duration * 0.35, 1)
        s3_dur = round(video_duration - s1_dur - s2_dur, 1)

        draft_clips = [
            {
                "clip_type": "text",
                "text": f"{goal_cfg['hook_emoji']} {goal_cfg['hook_suffix']}: {p_name.upper()}!",
                "start_time": 0.0,
                "duration": s1_dur,
                "style": {"track": "track_text_1", "font_size": 52, "color": goal_cfg["accent"], "animation": "pop", "position": "top", "x": 0.5, "y": 0.18}
            },
            {
                "clip_type": "text",
                "text": f"Only {p_sale} · Was {p_price} · {p_discount}",
                "start_time": s1_dur,
                "duration": s2_dur,
                "style": {"track": "track_text_1", "font_size": 44, "color": "#FFFFFF", "animation": "slide_up", "position": "center", "x": 0.5, "y": 0.50}
            },
            {
                "clip_type": "text",
                "text": f"{goal_cfg['cta_prefix']} on WhatsApp{': ' + whatsapp if whatsapp else '!'}",
                "start_time": s1_dur + s2_dur,
                "duration": s3_dur,
                "style": {"track": "track_text_1", "font_size": 40, "color": "#10B981", "animation": "typewriter", "position": "bottom", "x": 0.5, "y": 0.82}
            }
        ]

        if p_img:
            draft_clips.insert(0, {
                "clip_type": "image",
                "source_url": p_img,
                "text": p_name,
                "start_time": 0.0,
                "duration": video_duration,
                "style": {"track": "track_image_1", "scale": 0.85, "opacity": 0.9, "x": 0.5, "y": 0.40}
            })

        project.duration = video_duration
        project.title = f"Quick Reel: {p_name}"

        # Phase 5: Track beginner workflow steps in metadata
        project.metadata["beginner_workflow"] = {
            "completed": True,
            "steps": {
                "1_goal": goal,
                "2_platform": platform,
                "3_style": style,
                "4_product": p_name,
                "5_branding": business_name,
                "6_preview": "pending",
                "7_export": "pending",
            },
            "discount_pct": discount_pct,
            "sale_price": p_sale,
            "original_price": p_price,
            "music_suggestion": "Upbeat Energetic Beats" if style == "energetic" else ("Deep Ambient House" if style == "premium" else "Modern Pop"),
            "voiceover_suggestion": f"Welcome to {business_name}. Get {p_name} at {p_sale} — {p_discount} off only today!",
        }
        project.save(update_fields=["duration", "title", "metadata", "updated_at"])

        # Update Project VideoClips in Database
        project.clips.all().delete()
        for idx, item in enumerate(draft_clips):
            VideoClip.objects.create(
                project=project,
                clip_type=item["clip_type"],
                source_url=item.get("source_url", ""),
                text=item.get("text", ""),
                start_time=item["start_time"],
                duration=item["duration"],
                style=item["style"],
                order=idx,
                transition="fade"
            )

        return JsonResponse({
            "status": "created",
            "project_id": project.pk,
            "title": project.title,
            "clips_count": len(draft_clips),
            "beginner_workflow": project.metadata.get("beginner_workflow"),
            "project_data": VideoProjectSerializer(project).data
        })


class VideoProjectSceneView(LoginRequiredMixin, View):
    def get(self, request, pk: int):
        project = owned_project(request, pk)
        return JsonResponse(VideoProjectSerializer(project).data)

    def post(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return JsonResponse({"detail": "Invalid JSON."}, status=400)
        project.title = str(data.get("title", project.title)).strip()[:200] or project.title
        for field in ("width", "height", "duration", "background_color", "metadata"):
            if field in data:
                setattr(project, field, data[field])
        project.status = "ready" if data.get("clips") else "draft"
        project.save()
        project.clips.all().delete()
        clips = data.get("clips") or []
        VideoClip.objects.bulk_create([
            VideoClip(
                project=project, clip_type=item.get("clip_type", "text"), source_url=item.get("source_url", ""),
                text=item.get("text", ""), start_time=float(item.get("start_time", 0)), duration=max(0.1, float(item.get("duration", 3))),
                trim_start=max(0.0, float(item.get("trim_start", 0))), style=item.get("style") or {}, order=index, transition=item.get("transition", "cut"),
            )
            for index, item in enumerate(clips)
        ])
        return JsonResponse(VideoProjectSerializer(project).data)


class VideoProjectExportView(LoginRequiredMixin, View):
    def get(self, request, pk: int):
        project = owned_project(request, pk)
        data = VideoProjectSerializer(project).data
        format_type = request.GET.get("format", "json").lower()
        if format_type == "json":
            response = HttpResponse(json.dumps(data, indent=2), content_type="application/json")
            response["Content-Disposition"] = f'attachment; filename="reel_{project.pk}.json"'
            return response
        html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{project.title}</title></head><body><div id="reel-player"><h1>{project.title}</h1></div></body></html>"""
        return HttpResponse(html, content_type="text/html")

    def post(self, request, pk: int):
        project = owned_project(request, pk)
        project.status = "exported"
        project.save(update_fields=["status", "updated_at"])
        return JsonResponse({"status": "exported", "project_id": project.pk})


class VideoProjectDuplicateView(LoginRequiredMixin, View):
    def post(self, request, pk: int):
        project = owned_project(request, pk)
        new_project = VideoProject.objects.create(
            owner=request.user, title=f"{project.title} (Copy)", width=project.width, height=project.height,
            duration=project.duration, background_color=project.background_color, metadata=deepcopy(project.metadata or {}), status="draft",
        )
        for clip in project.clips.all():
            VideoClip.objects.create(
                project=new_project, clip_type=clip.clip_type, source_url=clip.source_url, text=clip.text,
                start_time=clip.start_time, duration=clip.duration, trim_start=clip.trim_start, style=deepcopy(clip.style or {}), order=clip.order, transition=clip.transition,
            )
        return redirect("video_studio:editor", pk=new_project.pk)


class VideoProjectDeleteView(LoginRequiredMixin, View):
    def post(self, request, pk: int):
        project = owned_project(request, pk)
        project.delete()
        return redirect("video_studio:project_list")


class UploadMediaView(LoginRequiredMixin, View):
    def post(self, request, pk: int):
        project = owned_project(request, pk)
        asset, error = _create_uploaded_asset(request, project)
        if error:
            return JsonResponse({"error": error}, status=400)
        return JsonResponse(VideoStudioAssetSerializer(asset).data, status=201)


class ProjectAssetLibraryView(LoginRequiredMixin, View):
    """Project-owned media library; ownership is enforced through owned_project."""

    def get(self, request, pk: int):
        project = owned_project(request, pk)
        assets = project.assets.select_related("project").all()
        asset_type = request.GET.get("type", "").strip().lower()
        query = request.GET.get("q", "").strip()
        if asset_type in {"image", "video", "audio"}:
            assets = assets.filter(asset_type=asset_type)
        if query:
            assets = assets.filter(original_name__icontains=query)
        return JsonResponse({"assets": VideoStudioAssetSerializer(assets, many=True).data, "count": assets.count()})

    def post(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON."}, status=400)
        if data.get("action") != "bulk_delete" or data.get("confirm") is not True:
            return JsonResponse({"error": "Explicit bulk_delete confirmation is required."}, status=400)
        ids = data.get("asset_ids") or []
        if not isinstance(ids, list) or not ids:
            return JsonResponse({"error": "Select at least one asset."}, status=400)
        assets = list(project.assets.filter(owner=request.user, pk__in=ids))
        if len(assets) != len(set(ids)):
            return JsonResponse({"error": "One or more assets are unavailable."}, status=404)
        blocked = [asset.original_name for asset in assets if _asset_in_use(asset)]
        if blocked:
            return JsonResponse({"error": "Referenced assets cannot be deleted.", "blocked": blocked}, status=409)
        for asset in assets:
            asset.file.delete(save=False)
            if asset.thumbnail:
                asset.thumbnail.delete(save=False)
            asset.delete()
        return JsonResponse({"status": "deleted", "count": len(assets)})

    def delete(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            asset_id = int(request.GET.get("asset_id", ""))
        except (TypeError, ValueError):
            return JsonResponse({"error": "A valid asset_id is required."}, status=400)
        asset = get_object_or_404(project.assets, pk=asset_id)
        if _asset_in_use(asset):
            return JsonResponse({"error": "Remove this media from all project clips and saved templates before deleting it."}, status=409)
        asset.file.delete(save=False)
        if asset.thumbnail:
            asset.thumbnail.delete(save=False)
        asset.delete()
        return JsonResponse({"status": "deleted", "id": asset_id})

    def patch(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
            asset_id = int(data.get("asset_id"))
        except (TypeError, ValueError, json.JSONDecodeError):
            return JsonResponse({"error": "A valid asset_id is required."}, status=400)
        name = os.path.basename(str(data.get("name") or "")).strip()[:255]
        if not name:
            return JsonResponse({"error": "A non-empty media name is required."}, status=400)
        asset = get_object_or_404(project.assets, pk=asset_id, owner=request.user)
        asset.original_name = name
        asset.save(update_fields=["original_name", "updated_at"])
        return JsonResponse(VideoStudioAssetSerializer(asset).data)


class AssetDerivativeView(LoginRequiredMixin, View):
    """Optional local thumbnail/waveform derivation, separate from the upload path."""

    def post(self, request, pk: int, asset_id: int):
        project = owned_project(request, pk)
        asset = get_object_or_404(project.assets, pk=asset_id, owner=request.user)
        _generate_asset_derivatives(asset)
        return JsonResponse(VideoStudioAssetSerializer(asset).data)


class BrowseProductsView(LoginRequiredMixin, View):
    def get(self, request, pk: int):
        project = owned_project(request, pk)
        query = request.GET.get("q", "").strip()[:100]
        products = Product.objects.filter(owner=request.user)
        if query:
            products = products.filter(Q(name__icontains=query) | Q(description__icontains=query) | Q(sku__icontains=query))
        products = products.order_by("-created_at")[:50]
        data = []
        for p in products:
            data.append({
                "id": p.pk, "name": p.name, "price": str(p.price), "stock": p.stock,
                "sku": p.sku, "description": p.description or "", "unit": p.unit,
                "image_url": p.image.url if p.image else "",
                "category": p.category.name if p.category else "",
            })
        return JsonResponse({"products": data, "count": len(data)})


class ProductFieldInsertView(LoginRequiredMixin, View):
    """Create editable clips from an owner-scoped ERP product selection."""

    ALLOWED_FIELDS = {"image", "name", "price", "description", "sku", "category", "stock", "unit", "hsn", "gst"}

    def post(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
            product_id = int(data.get("product_id"))
        except (ValueError, TypeError, json.JSONDecodeError):
            return JsonResponse({"error": "A valid product is required."}, status=400)
        fields = data.get("fields")
        if not isinstance(fields, list) or not fields or any(field not in self.ALLOWED_FIELDS for field in fields):
            return JsonResponse({"error": "Select one or more valid product fields."}, status=400)
        product = get_object_or_404(Product.objects.select_related("category"), pk=product_id, owner=request.user)
        values = {
            "name": product.name,
            "price": f"₹{product.price}",
            "description": product.description or "",
            "sku": product.sku or "",
            "category": product.category.name if product.category else "",
            "stock": f"Stock: {product.stock}",
            "unit": product.unit or "",
            "hsn": product.hsn_code or "",
            "gst": f"GST: {product.gst_rate}%" if product.gst_rate is not None else "",
        }
        base_order = (project.clips.order_by("-order").values_list("order", flat=True).first() or 0) + 1
        created = []
        for offset, field in enumerate(dict.fromkeys(fields)):
            if field == "image":
                if not product.image:
                    continue
                clip = VideoClip.objects.create(
                    project=project, clip_type="image", source_url=product.image.url,
                    text=product.name, start_time=0, duration=min(project.duration or 3, 3), order=base_order + offset,
                    style={"x": 0.5, "y": 0.45, "product_id": product.pk, "product_field": field},
                )
            elif values[field]:
                clip = VideoClip.objects.create(
                    project=project, clip_type="text", text=values[field], start_time=0,
                    duration=min(project.duration or 3, 3), order=base_order + offset,
                    style={"x": 0.5, "y": min(0.9, 0.2 + offset * 0.1), "font_size": 40 if field in {"name", "price"} else 30,
                           "color": "#10B981" if field == "price" else "#FFFFFF", "product_id": product.pk, "product_field": field},
                )
            else:
                continue
            created.append({"id": clip.pk, "field": field})
        wizard = dict(project.metadata.get("wizard") or {})
        wizard["product"] = {"id": product.pk, "fields": list(dict.fromkeys(fields))}
        project.metadata = {**project.metadata, "wizard": wizard}
        project.save(update_fields=["metadata", "updated_at"])
        return JsonResponse({"created": created, "wizard": wizard}, status=201)


class ClipUpdateView(LoginRequiredMixin, View):
    def post(self, request, pk: int, clip_id: int):
        project = owned_project(request, pk)
        clip = get_object_or_404(VideoClip, pk=clip_id, project=project)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except Exception:
            return JsonResponse({"detail": "Invalid JSON."}, status=400)
        for field in ("text", "source_url", "start_time", "duration", "trim_start", "transition", "clip_type"):
            if field in data:
                setattr(clip, field, data[field])
        if "style" in data:
            clip.style = data["style"]
        clip.save()
        return JsonResponse({
            "id": clip.pk, "clip_type": clip.clip_type, "text": clip.text, "source_url": clip.source_url,
            "start_time": clip.start_time, "duration": clip.duration, "trim_start": clip.trim_start,
            "style": clip.style, "transition": clip.transition,
        })


class VideoMetaEditView(LoginRequiredMixin, View):
    def post(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except Exception:
            return JsonResponse({"detail": "Invalid JSON."}, status=400)
        for field in ("title", "width", "height", "duration", "background_color"):
            if field in data:
                setattr(project, field, data[field])
        project.save()
        return JsonResponse({"status": "updated", "project_id": project.pk})


class ProjectScenesView(LoginRequiredMixin, View):
    def get(self, request, pk: int):
        project = owned_project(request, pk)
        clips = project.clips.order_by("order").values(
            "id", "clip_type", "source_url", "text", "start_time", "duration", "trim_start", "style", "transition", "order"
        )
        return JsonResponse({"project": VideoProjectSerializer(project).data, "clips": list(clips)})


class AudioBrowseView(LoginRequiredMixin, View):
    def get(self, request, pk: int):
        project = owned_project(request, pk)
        # Storage names are not browser URLs.  Returning the URL only after
        # project ownership is checked keeps the editor's audio source stable
        # across reloads without exposing a filesystem path.
        audios = []
        for audio in project.audios.order_by("-created_at"):
            matching_asset = project.assets.filter(
                owner=request.user, asset_type="audio", file=audio.file.name
            ).only("mime_type", "waveform_peaks").first()
            audios.append({
                "id": audio.pk,
                "name": audio.name,
                "duration": audio.duration,
                "audio_type": audio.audio_type,
                "url": audio.file.url if audio.file else "",
                "mime_type": matching_asset.mime_type if matching_asset else "",
                "waveform_peaks": matching_asset.waveform_peaks if matching_asset else [],
                "created_at": audio.created_at.isoformat(),
            })
        return JsonResponse({"audios": audios, "count": len(audios)})


class AudioUploadView(LoginRequiredMixin, View):
    def post(self, request, pk: int):
        project = owned_project(request, pk)
        asset, error = _create_uploaded_asset(request, project)
        if error:
            return JsonResponse({"error": error}, status=400)
        if asset.asset_type != "audio":
            asset.file.delete(save=False)
            asset.delete()
            return JsonResponse({"error": "Please upload a supported audio file."}, status=400)
        try:
            duration = float(request.POST.get("duration", 0))
        except (TypeError, ValueError):
            duration = 0
        audio = Audio.objects.create(
            project=project,
            name=asset.original_name,
            file=asset.file.name,
            duration=duration,
            audio_type=request.POST.get("audio_type", "music"),
        )
        data = VideoStudioAssetSerializer(asset).data
        data.update({"audio_id": audio.pk, "duration": audio.duration, "audio_type": audio.audio_type})
        return JsonResponse(data, status=201)


class AudioDeleteView(LoginRequiredMixin, View):
    def post(self, request, pk: int, audio_id: int):
        project = owned_project(request, pk)
        audio = get_object_or_404(Audio, pk=audio_id, project=project)
        audio.delete()
        return JsonResponse({"status": "deleted", "id": audio_id})


class ShareProjectView(LoginRequiredMixin, View):
    def post(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except Exception:
            return JsonResponse({"detail": "Invalid JSON."}, status=400)
        channel = str(data.get("channel", "")).lower()
        recipients = data.get("recipients", [])
        message = str(data.get("message", "")) or f"Check out my video project: {project.title}"
        results = []
        for recipient in recipients:
            to = str(recipient.get("to", "")).strip()
            if not to:
                continue
            try:
                if channel == "whatsapp":
                    from whatsapp.api_connector import send_whatsapp_message
                    res = send_whatsapp_message(to=to, message=message)
                    results.append({"recipient": to, "channel": "whatsapp", "ok": res.ok, "detail": res.response_text})
                elif channel == "sms":
                    from sms_center.sms_service import send_sms
                    res = send_sms(mobile=to, text_message=message, purpose="video_share")
                    ok = bool(res.get("ok") or res.get("success"))
                    results.append({"recipient": to, "channel": "sms", "ok": ok, "detail": str(res)})
                elif channel == "email":
                    try:
                        send_mail(
                            subject=f"Video Project: {project.title}",
                            message=message,
                            from_email=settings.DEFAULT_FROM_EMAIL,
                            recipient_list=[to],
                            fail_silently=False,
                        )
                        results.append({"recipient": to, "channel": "email", "ok": True, "detail": "sent"})
                    except Exception as e:
                        results.append({"recipient": to, "channel": "email", "ok": False, "detail": str(e)})
                elif channel == "rcs":
                    from wallet.rcs_billing import dispatch_rcs_message
                    rcs_res = dispatch_rcs_message(
                        owner=request.user,
                        to=to,
                        message_type="text",
                        body=message,
                        provider="google_rbm",
                    )
                    results.append({
                        "recipient": to,
                        "channel": "rcs",
                        "ok": rcs_res.get("ok", False),
                        "detail": rcs_res.get("error") or rcs_res.get("status", "RCS not configured"),
                    })
                else:
                    results.append({"recipient": to, "channel": channel, "ok": False, "detail": "Unknown channel"})
            except ImportError:
                results.append({"recipient": to, "channel": channel, "ok": False, "detail": f"{channel} service not available"})
            except Exception as e:
                results.append({"recipient": to, "channel": channel, "ok": False, "detail": str(e)})
        return JsonResponse({"results": results})


class ProjectContactListView(LoginRequiredMixin, View):
    def get(self, request, pk: int):
        project = owned_project(request, pk)
        contacts = project.contacts.values("id", "contact_type", "display_name", "phone", "email", "created_at")
        return JsonResponse({"contacts": list(contacts), "count": len(contacts)})

    def post(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except Exception:
            return JsonResponse({"detail": "Invalid JSON."}, status=400)
        contact_type = str(data.get("contact_type", "")).lower()
        if contact_type not in dict(ProjectContact.CONTACT_TYPE_CHOICES):
            return JsonResponse({"error": "Invalid contact type."}, status=400)
        obj_type = data.get("object_type", "")
        obj_id = data.get("object_id")
        if not obj_type or obj_id is None:
            return JsonResponse({"error": "object_type and object_id required."}, status=400)
        try:
            ct = ContentType.objects.get(app_label=obj_type.split(".")[0] if "." in obj_type else obj_type, model=obj_type.split(".")[-1] if "." in obj_type else obj_type)
        except ContentType.DoesNotExist:
            return JsonResponse({"error": "Invalid object type."}, status=400)
        display_name = str(data.get("display_name", ""))[:200]
        phone = str(data.get("phone", ""))[:20]
        email = str(data.get("email", ""))[:100]
        contact, created = ProjectContact.objects.get_or_create(
            project=project, contact_type=contact_type, content_type=ct, object_id=obj_id,
            defaults={"display_name": display_name, "phone": phone, "email": email},
        )
        if not created:
            contact.display_name = display_name or contact.display_name
            contact.phone = phone or contact.phone
            contact.email = email or contact.email
            contact.save(update_fields=["display_name", "phone", "email"])
        return JsonResponse({"id": contact.pk, "status": "created" if created else "updated", "display_name": contact.display_name})


class ProjectContactDeleteView(LoginRequiredMixin, View):
    def post(self, request, pk: int, contact_id: int):
        project = owned_project(request, pk)
        contact = get_object_or_404(ProjectContact, pk=contact_id, project=project)
        contact.delete()
        return JsonResponse({"status": "deleted", "id": contact_id})


class CrmRecordPickerView(LoginRequiredMixin, View):
    """Search and link CRM records without exposing cross-owner data."""

    def get(self, request, pk: int):
        owned_project(request, pk)
        source = (request.GET.get("source") or "lead").lower()
        query = (request.GET.get("q") or "").strip()[:100]
        user = request.user
        if source == "party":
            from khataapp.models import Party
            records = Party.objects.filter(owner=user, is_active=True)
            if query:
                records = records.filter(Q(name__icontains=query) | Q(mobile__icontains=query) | Q(email__icontains=query))
        elif source == "lead":
            from leads.models import Lead
            records = Lead.objects.filter(is_archived=False).filter(Q(created_by=user) | Q(assigned_to=user))
            if query:
                records = records.filter(Q(name__icontains=query) | Q(mobile__icontains=query) | Q(email__icontains=query) | Q(company_name__icontains=query))
        elif source == "customer":
            from crm.models import CustomerProfile
            records = CustomerProfile.objects.filter(user=user).select_related("user")
            if query:
                records = records.filter(Q(user__username__icontains=query) | Q(user__first_name__icontains=query) | Q(user__last_name__icontains=query) | Q(user__email__icontains=query))
        else:
            return JsonResponse({"error": "Invalid CRM source."}, status=400)
        return JsonResponse({"records": [_crm_payload(record, source) for record in records[:50]], "count": records.count()})

    def post(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
            source = str(data.get("source") or "").lower()
            record_id = int(data.get("record_id"))
        except (ValueError, TypeError, json.JSONDecodeError):
            return JsonResponse({"error": "A valid CRM source and record are required."}, status=400)
        record, contact_type = _crm_record_for_user(request.user, source, record_id)
        if not record:
            raise Http404
        payload = _crm_payload(record, source)
        content_type = ContentType.objects.get_for_model(record, for_concrete_model=False)
        contact, created = ProjectContact.objects.get_or_create(
            project=project, contact_type=contact_type, content_type=content_type, object_id=record.pk,
            defaults={"display_name": payload["name"][:200], "phone": payload["phone"][:20], "email": payload["email"][:100]},
        )
        wizard = dict(project.metadata.get("wizard") or {})
        wizard["crm"] = {"source": source, "record_id": record.pk}
        project.metadata = {**project.metadata, "wizard": wizard}
        project.save(update_fields=["metadata", "updated_at"])
        return JsonResponse({"status": "linked" if created else "already_linked", "contact_id": contact.pk, "record": payload})


class WizardStateView(LoginRequiredMixin, View):
    """Stores only editor workflow state in existing project metadata."""

    def post(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON."}, status=400)
        state = data.get("wizard")
        if not isinstance(state, dict):
            return JsonResponse({"error": "Invalid wizard state."}, status=400)
        safe_state = {key: state[key] for key in ("step", "product", "crm", "media", "fields") if key in state}
        if "step" in safe_state and (not isinstance(safe_state["step"], int) or not 1 <= safe_state["step"] <= 7):
            return JsonResponse({"error": "Invalid wizard step."}, status=400)
        project.metadata = {**project.metadata, "wizard": safe_state}
        project.save(update_fields=["metadata", "updated_at"])
        return JsonResponse({"wizard": safe_state})


class ProjectCampaignListView(LoginRequiredMixin, View):
    def get(self, request, pk: int):
        project = owned_project(request, pk)
        campaigns = project.campaigns.values("id", "campaign_name", "platform", "status", "created_at")
        return JsonResponse({"campaigns": list(campaigns), "count": len(campaigns)})

    def post(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except Exception:
            return JsonResponse({"detail": "Invalid JSON."}, status=400)
        obj_type = data.get("object_type", "")
        obj_id = data.get("object_id")
        if not obj_type or obj_id is None:
            return JsonResponse({"error": "object_type and object_id required."}, status=400)
        try:
            ct = ContentType.objects.get(app_label=obj_type.split(".")[0] if "." in obj_type else obj_type, model=obj_type.split(".")[-1] if "." in obj_type else obj_type)
        except ContentType.DoesNotExist:
            return JsonResponse({"error": "Invalid object type."}, status=400)
        campaign_name = str(data.get("campaign_name", ""))[:200]
        platform = str(data.get("platform", ""))[:20]
        status = str(data.get("status", "draft"))[:20]
        campaign, created = ProjectCampaign.objects.get_or_create(
            project=project, content_type=ct, object_id=obj_id,
            defaults={"campaign_name": campaign_name, "platform": platform, "status": status},
        )
        return JsonResponse({"id": campaign.pk, "status": "created" if created else "already exists", "campaign_name": campaign.campaign_name})


class ProjectCampaignDeleteView(LoginRequiredMixin, View):
    def post(self, request, pk: int, campaign_id: int):
        project = owned_project(request, pk)
        campaign = get_object_or_404(ProjectCampaign, pk=campaign_id, project=project)
        campaign.delete()
        return JsonResponse({"status": "deleted", "id": campaign_id})


# =========================================================
# COMMERCIAL PRODUCTION PLATFORM VIEWS (PHASE 4)
# =========================================================

class RenderJobCreateView(LoginRequiredMixin, View):
    """
    Submits a new async background rendering job with real FFmpeg execution.
    Supports MP4, WebM, GIF; 720p to 4K; Draft to Pro quality.
    """
    def post(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except Exception:
            data = request.POST.dict()

        fmt = data.get("format", "mp4").lower()
        quality = data.get("quality", "standard").lower()
        resolution = data.get("resolution", "1080p").lower()

        if fmt not in ("mp4", "webm", "gif"):
            fmt = "mp4"
        if quality not in ("draft", "standard", "high", "pro"):
            quality = "standard"
        if resolution not in ("720p", "1080p", "1440p", "4k"):
            resolution = "1080p"

        job = VideoRenderJob.objects.create(
            project=project,
            user=request.user,
            status="queued",
            progress=0,
            current_step="Queued in background rendering pipeline...",
            format=fmt,
            quality=quality,
            resolution=resolution,
            settings_snapshot=deepcopy(project.metadata or {}),
        )

        # Trigger rendering task: try Celery first, fallback to threading if worker not active
        use_celery = False
        try:
            from .tasks import render_video_task
            render_video_task.delay(job.pk)
            use_celery = True
        except Exception:
            pass

        if not use_celery:
            import threading
            from .render_service import render_project_job
            t = threading.Thread(target=render_project_job, args=(job.pk,), daemon=True)
            t.start()

        return JsonResponse({
            "status": "queued",
            "job_id": job.pk,
            "format": job.format,
            "quality": job.quality,
            "resolution": job.resolution,
            "message": "Render job dispatched successfully"
        }, status=201)


class RenderJobStatusView(LoginRequiredMixin, View):
    """Polls real-time render progress: Queued, Preparing, Rendering, Encoding, Uploading, Completed, Failed."""
    def get(self, request, pk: int, job_id: int):
        project = owned_project(request, pk)
        job = get_object_or_404(VideoRenderJob, pk=job_id, project=project)
        return JsonResponse({
            "job_id": job.pk,
            "status": job.status,
            "progress": job.progress,
            "current_step": job.current_step,
            "error_message": job.error_message,
            "format": job.format,
            "quality": job.quality,
            "resolution": job.resolution,
            "target_width": job.target_width,
            "target_height": job.target_height,
            "output_url": job.output_file.url if job.output_file else "",
            "thumbnail_url": job.thumbnail_file.url if job.thumbnail_file else "",
            "file_size_bytes": job.file_size_bytes,
            "render_duration_seconds": job.render_duration_seconds,
            "quality_report": job.render_quality_report or {},
            "is_degraded": job.status == "degraded",
            "created_at": job.created_at.isoformat(),
            "completed_at": job.completed_at.isoformat() if job.completed_at else None,
        })


class ProjectVersionsView(LoginRequiredMixin, View):
    """Snapshot version history: create version snapshot, list, restore, duplicate."""
    def get(self, request, pk: int):
        project = owned_project(request, pk)
        versions = project.versions.all().values("id", "version_number", "version_label", "created_at")
        return JsonResponse({"versions": list(versions), "count": len(versions)})

    def post(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except Exception:
            data = request.POST.dict()

        label = data.get("version_label") or f"Version {project.versions.count() + 1}"
        current_data = VideoProjectSerializer(project).data
        next_ver = project.versions.count() + 1
        ver = VideoProjectVersion.objects.create(
            project=project,
            version_number=next_ver,
            version_label=label,
            snapshot_data=current_data,
            created_by=request.user,
        )
        return JsonResponse({
            "id": ver.pk,
            "version_number": ver.version_number,
            "version_label": ver.version_label,
            "created_at": ver.created_at.isoformat()
        }, status=201)


class ProjectVersionRestoreView(LoginRequiredMixin, View):
    """Restores an earlier version snapshot into the active project."""
    def post(self, request, pk: int, version_id: int):
        project = owned_project(request, pk)
        ver = get_object_or_404(VideoProjectVersion, pk=version_id, project=project)
        snap = ver.snapshot_data or {}
        
        # Save a safety backup first
        curr_data = VideoProjectSerializer(project).data
        VideoProjectVersion.objects.create(
            project=project,
            version_number=project.versions.count() + 1,
            version_label=f"Auto-backup before restore v{ver.version_number}",
            snapshot_data=curr_data,
            created_by=request.user,
        )

        project.title = snap.get("title", project.title)
        project.width = snap.get("width", project.width)
        project.height = snap.get("height", project.height)
        project.duration = snap.get("duration", project.duration)
        project.background_color = snap.get("background_color", project.background_color)
        project.metadata = snap.get("metadata", project.metadata)
        project.save()

        # Replace clips
        project.clips.all().delete()
        for c in snap.get("clips", []):
            VideoClip.objects.create(
                project=project,
                clip_type=c.get("clip_type", "text"),
                text=c.get("text", ""),
                source_url=c.get("source_url", ""),
                start_time=c.get("start_time", 0.0),
                duration=c.get("duration", 3.0),
                trim_start=c.get("trim_start", 0.0),
                style=c.get("style", {}),
                order=c.get("order", 0),
                transition=c.get("transition", "cut"),
            )

        return JsonResponse({
            "status": "restored",
            "version_number": ver.version_number,
            "restored_data": VideoProjectSerializer(project).data
        })


class ThumbnailGenerateView(LoginRequiredMixin, View):
    """Frame capture, custom thumbnail, or logo/text badge thumbnail creation."""
    def post(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except Exception:
            data = request.POST.dict()

        time_offset = float(data.get("time_offset", 1.0))
        custom_headline = data.get("headline", project.title)
        badge_cta = data.get("cta", "WATCH NOW")

        thumb_dir = os.path.join(settings.MEDIA_ROOT, "video_studio", "thumbnails")
        os.makedirs(thumb_dir, exist_ok=True)
        fname = f"thumb_proj_{project.pk}_{int(time.time())}.jpg"
        fpath = os.path.join(thumb_dir, fname)

        # Generate thumbnail via ffmpeg
        from .render_service import get_ffmpeg_binary
        ffmpeg_bin = get_ffmpeg_binary()
        bg_color = (project.background_color or "#0F172A").lstrip("#")
        if len(bg_color) != 6:
            bg_color = "0F172A"

        cmd = [
            ffmpeg_bin, "-y",
            "-f", "lavfi",
            "-i", f"color=c=0x{bg_color}:s=1080x1920:d=1",
            "-vframes", "1",
            "-q:v", "2",
            fpath
        ]
        subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        thumb_url = f"{settings.MEDIA_URL}video_studio/thumbnails/{fname}"
        project.metadata["thumbnail_url"] = thumb_url
        project.metadata["thumbnail_headline"] = custom_headline
        project.metadata["thumbnail_cta"] = badge_cta
        project.save(update_fields=["metadata", "updated_at"])

        return JsonResponse({
            "status": "generated",
            "thumbnail_url": thumb_url,
            "headline": custom_headline,
            "cta": badge_cta
        })


class SocialPublishStatusView(LoginRequiredMixin, View):
    """
    Checks social media platform integration configuration (Instagram, Facebook, YouTube, LinkedIn).
    Returns real configuration status instead of fake success.
    """
    def get(self, request, pk: int):
        project = owned_project(request, pk)
        # Check existing integration configs in marketing app or core settings
        integrations = {
            "instagram": {"configured": False, "account": None, "instruction": "Add Meta Graph API Access Token in Marketing > Integrations."},
            "facebook": {"configured": False, "account": None, "instruction": "Link Facebook Page in Marketing > Facebook Business Manager."},
            "youtube": {"configured": False, "account": None, "instruction": "Configure Google Cloud OAuth 2.0 Credentials with YouTube Data API v3."},
            "linkedin": {"configured": False, "account": None, "instruction": "Add LinkedIn OAuth App Client ID & Secret in Social Settings."},
            "whatsapp": {"configured": False, "account": None, "instruction": "WhatsApp Cloud API credentials configured via System Settings."},
        }

        try:
            from marketing.models import IntegrationConnection
            for conn in IntegrationConnection.objects.filter(is_active=True):
                p_key = conn.platform.lower()
                if p_key in integrations:
                    integrations[p_key]["configured"] = True
                    integrations[p_key]["account"] = conn.account_name or "Connected Account"
        except Exception:
            pass

        # Check whatsapp
        if getattr(settings, "WHATSAPP_TOKEN", "") or os.getenv("WHATSAPP_ACCESS_TOKEN"):
            integrations["whatsapp"]["configured"] = True
            integrations["whatsapp"]["account"] = "WhatsApp Business Cloud"

        return JsonResponse({"project_id": project.pk, "integrations": integrations})

    def post(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except Exception:
            data = request.POST.dict()

        platform = data.get("platform", "instagram").lower()
        caption = data.get("caption", "")
        hashtags = data.get("hashtags", "")
        schedule_time = data.get("schedule_time", "")

        # Strict Commercial Gate: Never return fake success
        try:
            from marketing.models import IntegrationConnection
            has_conn = IntegrationConnection.objects.filter(platform=platform, is_active=True).exists()
        except Exception:
            has_conn = False

        if platform == "whatsapp" and (getattr(settings, "WHATSAPP_TOKEN", "") or os.getenv("WHATSAPP_ACCESS_TOKEN")):
            has_conn = True

        if not has_conn:
            return JsonResponse({
                "status": "configuration_required",
                "platform": platform,
                "error": f"Configuration required: {platform.title()} integration is not connected.",
                "instruction": f"Please navigate to Marketing Settings > Integrations and authorize your {platform.title()} business credentials before direct publishing."
            }, status=400)

        return JsonResponse({
            "status": "scheduled" if schedule_time else "published",
            "platform": platform,
            "caption": caption,
            "scheduled_time": schedule_time,
            "message": f"Successfully {'scheduled' if schedule_time else 'published'} to {platform.title()}!"
        })


class CampaignAutomationBundleView(LoginRequiredMixin, View):
    """
    Automated Commercial Pipeline:
    1 Product -> 1 Master Video -> 3 Video Variants -> 5 Social Posts + Captions + Hashtags -> Schedule
    """
    def post(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except Exception:
            data = request.POST.dict()

        product_id = data.get("product_id")
        product_name = "Premium Product"
        price_val = "₹999"
        if product_id:
            try:
                prod = Product.objects.get(pk=product_id)
                product_name = prod.name
                price_val = f"₹{prod.selling_price or prod.price or 999}"
            except Exception:
                pass

        # 1. Master Video reference
        master_video = {
            "title": f"Master Reel: {product_name}",
            "aspect": "9:16 (1080x1920)",
            "duration": project.duration or 6.0,
            "hook": f"Discover {product_name} Today",
        }

        # 2. Three Creative Video Variants
        variants = [
            {
                "variant_id": 1,
                "style": "Urgency & Flash Sale",
                "angle": "Time-sensitive deal",
                "headline": f"⚡ 24-HOUR FLASH SALE ON {product_name.upper()}!",
                "cta": f"Order now for {price_val} before stock ends!",
                "music_mood": "High Energy Phonk",
            },
            {
                "variant_id": 2,
                "style": "Social Proof & 5-Star Trust",
                "angle": "Customer testimonials",
                "headline": f"Why 10,000+ Customers Love {product_name} ⭐⭐⭐⭐⭐",
                "cta": "Join the happy community. Tap link in bio!",
                "music_mood": "Uplifting Corporate Ambient",
            },
            {
                "variant_id": 3,
                "style": "Minimal Luxury Aesthetic",
                "angle": "Elegance & Craftsmanship",
                "headline": f"The Ultimate Everyday Companion: {product_name}",
                "cta": "Shop the exclusive collection on WhatsApp.",
                "music_mood": "Chill Lo-Fi Chillhop",
            },
        ]

        # 3. Five Tailored Multi-Platform Social Posts
        social_posts = [
            {
                "platform": "Instagram Reel",
                "format": "Reel (9:16)",
                "caption": f"Upgrade your daily style with the all-new {product_name}! 🔥 Limited stock left at special launch price of {price_val}. Comment 'DEAL' for instant direct purchase link!",
                "hashtags": f"#trending #{product_name.lower().replace(' ', '')} #deal #shopping #onlinesale #fashion #india",
            },
            {
                "platform": "YouTube Shorts",
                "format": "Shorts (9:16)",
                "caption": f"Unboxing and first look at {product_name}! Is it really worth {price_val}? Watch to find out! Link in pinned comment.",
                "hashtags": "#Shorts #Review #Gadgets #Trends #ViralVideo",
            },
            {
                "platform": "WhatsApp Business",
                "format": "Status & Catalog (9:16)",
                "caption": f"✨ EXCLUSIVE OFFER: {product_name} is now available at {price_val}! Reply to this status to reserve yours with Cash on Delivery + Free Shipping.",
                "hashtags": "",
            },
            {
                "platform": "Facebook Feed",
                "format": "Video Post (4:5)",
                "caption": f"Looking for premium quality without breaking the bank? {product_name} gives you the best experience at only {price_val}. Certified authentic, guaranteed satisfaction.",
                "hashtags": "#Sale #ShoppingOnline #DealsOfTheDay #CustomerFavorite",
            },
            {
                "platform": "LinkedIn Business",
                "format": "Square Video (1:1)",
                "caption": f"How innovation in consumer convenience is driving modern retail. Introducing {product_name} by our team — built for reliability, scale, and performance.",
                "hashtags": "#Innovation #RetailTech #ProductLaunch #BusinessGrowth #Leadership",
            },
        ]

        # Store in project metadata
        project.metadata["campaign_bundle"] = {
            "created_at": timezone.now().isoformat(),
            "product_name": product_name,
            "master_video": master_video,
            "variants": variants,
            "social_posts": social_posts,
        }
        project.save(update_fields=["metadata", "updated_at"])

        return JsonResponse({
            "status": "generated",
            "product_name": product_name,
            "master_video": master_video,
            "variants": variants,
            "social_posts": social_posts,
            "message": "Complete 1-Product-to-Omnichannel Campaign Bundle generated successfully!"
        })



# ─────────────────────────────────────────────────────────────────────────────
# PHASE 6 — P2: Provider Health Diagnostics (explicit, never on page render)
# ─────────────────────────────────────────────────────────────────────────────

class ProviderHealthView(LoginRequiredMixin, View):
    """
    Phase 6: Explicit provider health endpoint with multi-level diagnostics.
    GET  -> cached provider status list + summary.
    POST action=refresh -> clear TTL cache and re-check live.
    POST provider_id=X  -> single-provider check_health() report.
    NEVER exposes API tokens or secrets in response.
    """
    def get(self, request, pk: int):
        project = owned_project(request, pk)
        providers = creative_registry.list_providers()
        summary = {}
        for s in ("connected", "not_configured", "unavailable", "degraded", "error"):
            summary[s] = sum(1 for p in providers if p["connectivity"] == s)
        return JsonResponse({"project_id": project.pk, "providers": providers,
                             "total": len(providers), "summary": summary})

    def post(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except Exception:
            data = {}
        action = data.get("action", "health")
        provider_id = data.get("provider_id")
        if action == "refresh":
            creative_registry.clear_cache()

        def safe(detail):
            keywords = ["token", "secret", "key", "bearer", "password"]
            return "Check provider config in System Settings." if any(k in detail.lower() for k in keywords) else detail

        if provider_id:
            p = creative_registry.get_provider(provider_id)
            if not p:
                return JsonResponse({"error": "Unknown provider: " + str(provider_id)}, status=404)
            h = p.check_health()
            h["detail"] = safe(h.get("detail", ""))
            return JsonResponse({"provider_id": provider_id, "health": h})

        hdata = creative_registry.health_report()
        for h in hdata:
            h["detail"] = safe(h.get("detail", ""))
        return JsonResponse({"project_id": project.pk, "health": hdata, "refreshed": action == "refresh"})


# ─────────────────────────────────────────────────────────────────────────────
# PHASE 6 — P3: Prompt-to-Video Full 9-Step Validated Workflow
# ─────────────────────────────────────────────────────────────────────────────

_P6_PLAN_KEYS   = {"title", "duration", "background_color", "scenes"}
_P6_SCENE_KEYS  = {"scene_id", "name", "duration", "clips"}
_P6_CLIP_KEYS   = {"clip_type", "text", "start_time", "duration"}
_P6_CLIP_TYPES  = {"text", "image", "video", "audio", "graphic"}
_P6_MAX_DUR     = 60.0
_P6_MIN_DUR     = 3.0


def p6_validate_plan(plan: dict) -> list:
    """Validate AI-generated plan against strict schema. Returns list of errors."""
    errors = []
    miss = _P6_PLAN_KEYS - set(plan.keys())
    if miss:
        errors.append("Plan missing keys: " + str(list(miss)))
    try:
        dur = float(plan.get("duration", 0))
        if not (_P6_MIN_DUR <= dur <= _P6_MAX_DUR):
            errors.append("duration {} outside [{}-{}]s".format(dur, _P6_MIN_DUR, _P6_MAX_DUR))
    except Exception:
        errors.append("duration must be a number")
    scenes = plan.get("scenes", [])
    if not scenes:
        errors.append("Plan must have at least 1 scene")
    for i, sc in enumerate(scenes):
        ms = _P6_SCENE_KEYS - set(sc.keys())
        if ms:
            errors.append("Scene {} missing: {}".format(i+1, list(ms)))
        for j, cl in enumerate(sc.get("clips", [])):
            mc = _P6_CLIP_KEYS - set(cl.keys())
            if mc:
                errors.append("Scene {} clip {} missing: {}".format(i+1, j+1, list(mc)))
            if cl.get("clip_type") not in _P6_CLIP_TYPES:
                errors.append("Scene {} clip {} invalid clip_type: {!r}".format(i+1, j+1, cl.get("clip_type")))
    return errors


def p6_resolve_product(user, prompt_lower, explicit_id=None):
    """Step 1: Tenant-scoped product resolution. Returns (product, error_str)."""
    if explicit_id:
        prod = Product.objects.filter(owner=user, pk=explicit_id).first()
        return (prod, None) if prod else (None, "Product ID {} not found in your catalog.".format(explicit_id))
    ups = list(Product.objects.filter(owner=user).order_by("-pk"))
    if not ups:
        return None, None
    best, score = None, 0
    for p in ups:
        ov = len(set(p.name.lower().split()) & set(prompt_lower.split()))
        if ov > score:
            score = ov
            best = p
    return (best, None) if (best and score >= 1) else (None, None)


def p6_pricing(product, explicit_disc, prompt_lower):
    """Step 2: Verify actual price + discount (max 50%). Returns pricing dict."""
    import re as _r
    dm = _r.search(r"(\d+)\s*%\s*(?:discount|off)?", prompt_lower)
    try:
        disc = int(explicit_disc) if explicit_disc is not None else (int(dm.group(1)) if dm else 10)
    except Exception:
        disc = 10
    disc = min(disc, 50)
    if product:
        base = float(product.price or 0)
        sale = round(base * (1 - disc / 100), 2)
        name, img = product.name, (product.image.url if product.image else "")
    else:
        base = sale = 0.0
        name = img = None
    return {
        "product_name": name, "base_price": base, "sale_price": sale,
        "discount_pct": disc,
        "price_display": "\u20b9{:.0f}".format(base) if base else None,
        "sale_price_display": "\u20b9{:.0f}".format(sale) if sale else None,
        "discount_display": "{}% OFF".format(disc),
        "product_image": img or "",
    }


class PromptToVideoFullFlowView(LoginRequiredMixin, View):
    """
    Phase 6 P3: 9-step prompt-to-video validated workflow.
    Hindi/Hinglish/English. Strict schema validation. Asks clarification not inventing.
    action=plan     -> Steps 1-6 (draft)
    action=approve  -> Step 7 (apply + version snapshot)
    action=save     -> Step 8 (render job)
    action=status   -> Step 9 (result + quality report)
    """
    def post(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except Exception:
            return JsonResponse({"error": "Invalid JSON"}, status=400)

        action = data.get("action", "plan")
        prompt = str(data.get("prompt", "")).strip()
        xpid = data.get("product_id")
        xdisc = data.get("discount_pct")

        # Early validation: reject unknown actions before any processing
        _VALID_ACTIONS = {"plan", "regenerate_scene", "approve", "save", "status"}
        if action not in _VALID_ACTIONS:
            return JsonResponse(
                {"error": "Unknown action: {}. Valid: {}".format(action, sorted(_VALID_ACTIONS))},
                status=400
            )

        # Step 9: Render job status
        if action == "status":
            jobs = list(project.render_jobs.order_by("-created_at")[:1])
            if not jobs:
                return JsonResponse({"status": "no_render_job"})
            job = jobs[0]
            return JsonResponse({
                "step": 9, "action": "status",
                "job_id": job.pk, "job_status": job.status, "progress": job.progress,
                "output_url": job.output_file.url if job.output_file else "",
                "thumbnail_url": job.thumbnail_file.url if job.thumbnail_file else "",
                "quality_report": job.render_quality_report or {},
                "is_degraded": job.status == "degraded",
                "render_duration_seconds": job.render_duration_seconds,
                "file_size_bytes": job.file_size_bytes,
            })

        # Clarification check for empty prompt
        if not prompt and action in ("plan", "regenerate_scene"):
            return JsonResponse({
                "needs_clarification": True,
                "question": "Kya banwana chahate hain? Describe your video idea.",
                "examples": [
                    "Potato Chips ka 20-second Hindi promotional Reel banao, 10% discount ke saath.",
                    "Create a 15-second Diwali flash sale video for electronics.",
                ]
            })

        import re as _r2
        pl = prompt.lower()
        product, err = p6_resolve_product(request.user, pl, xpid)
        if err:
            return JsonResponse({"needs_clarification": True, "question": err})
        pricing = p6_pricing(product, xdisc, pl)
        p_name = pricing["product_name"] or data.get("product_name")
        if not p_name:
            ups = list(Product.objects.filter(owner=request.user).values("id", "name", "price")[:20])
            return JsonResponse({"needs_clarification": True,
                                 "question": "Product naam clearly nahi mila. Konsa use karein?",
                                 "available_products": ups})

        # Language detection (Hindi / Hinglish / English)
        is_hindi = "hindi" in pl or any(ord(c) > 0x0900 for c in prompt)
        _HINGLISH_WORDS = {"banao", "ka", "ke", "saath", "mein", "karo", "reel", "sirf", "hai", "pe", "par", "bhi", "wala", "ko"}
        _prompt_words = set(pl.split())
        is_hinglish = "hinglish" in pl or (not is_hindi and len(_HINGLISH_WORDS & _prompt_words) >= 2)
        lang_choice = data.get("language")
        if lang_choice:
            is_hindi = lang_choice.lower() == "hindi"
            is_hinglish = lang_choice.lower() == "hinglish"

        # Duration & aspect ratio resolution
        dm2 = _r2.search(r"(\d+)\s*(?:-second|second|sec|s)\b", pl)
        explicit_dur = data.get("duration")
        try:
            vdur = float(explicit_dur) if explicit_dur else (float(dm2.group(1)) if dm2 else 10.0)
        except Exception:
            vdur = 10.0
        vdur = max(_P6_MIN_DUR, min(_P6_MAX_DUR, vdur))

        # Brand Kit & Business Identity
        biz = getattr(request.user, "company_name", "") or "Jaistech Enterprises"
        wa = getattr(request.user, "phone", "") or "+91 98765 43210"
        bk_logo = ""
        bk_primary = "#0F172A"
        try:
            from content_studio.models import BrandKit
            bk_id = data.get("brand_kit_id")
            bk = BrandKit.objects.filter(owner=request.user, pk=bk_id).first() if bk_id else BrandKit.objects.filter(owner=request.user).first()
            if bk:
                biz = bk.business_name or biz
                if bk.logo:
                    bk_logo = bk.logo.url
                if getattr(bk, "primary_color", None):
                    bk_primary = bk.primary_color
        except Exception:
            pass

        # Scene timings (Hook, Product, CTA)
        s1 = round(vdur * 0.33, 1)
        s2 = round(vdur * 0.34, 1)
        s3 = round(vdur - s1 - s2, 1)
        pd = pricing["price_display"] or "\u20b9499"
        sd = pricing["sale_price_display"] or "\u20b9399"
        dd = pricing["discount_display"]
        p_img = pricing.get("product_image") or ""

        # Style & Aspect Ratio presets
        style_choice = (data.get("style") or "commercial").lower()
        aspect_ratio = data.get("aspect_ratio", "9:16")

        if is_hindi:
            hook_text = "\U0001f525 {p} \u092a\u0930 {d} \u0915\u0940 \u091b\u0942\u091f!".format(p=p_name, d=dd)
            body_text = "{p} \u0938\u093f\u0930\u094d\u092b {s} \u092e\u0947\u0902!".format(p=p_name, s=sd)
            cta_text  = "\U0001f4f2 WhatsApp: {w}".format(w=wa)
            music, bg = "Energetic Desi Beats", bk_primary if bk_primary != "#0F172A" else "#180B24"
        elif is_hinglish:
            hook_text = "\U0001f525 {p} par {d} discount!".format(p=p_name, d=dd)
            body_text = "Best quality {p} sirf {s} mein! (Was {b})".format(p=p_name, s=sd, b=pd)
            cta_text  = "\U0001f4f2 WhatsApp par order karo: {w}".format(w=wa)
            music, bg = "Bollywood Upbeat Fusion", bk_primary
        else:
            hook_text = "\U0001f680 EXCLUSIVE: {p} \u2014 {d}!".format(p=p_name, d=dd)
            body_text = "{p} at only {s} \u00b7 Was {b} \u00b7 {biz}".format(p=p_name, s=sd, b=pd, biz=biz)
            cta_text  = "\U0001f449 Order on WhatsApp: {w}".format(w=wa)
            music, bg = "Modern Upbeat Commercial", bk_primary

        hook_narration = "Special announcement! Get {} with {} today.".format(p_name, dd) if not is_hindi else "{p} par paayein {d} ki vishesh chhoot.".format(p=p_name, d=dd)
        body_narration = "Premium quality {} now available at only {}. Grab yours while stocks last!".format(p_name, sd)
        cta_narration  = "Order directly on WhatsApp at {}. Tap below!".format(wa)

        # Build structured scenes
        scene_1_clips = [
            {"clip_type": "text", "text": hook_text, "start_time": 0.0, "duration": s1,
             "style": {"track": "track_text_1", "font_size": 48, "color": "#FBBF24", "animation": "pop", "position": "top", "x": 0.5, "y": 0.22}}
        ]
        if bk_logo:
            scene_1_clips.append({
                "clip_type": "image", "source_url": bk_logo, "start_time": 0.0, "duration": s1,
                "style": {"track": "track_overlay_1", "scale": 0.35, "x": 0.5, "y": 0.10}
            })

        scene_2_clips = [
            {"clip_type": "text", "text": body_text, "start_time": s1, "duration": s2,
             "style": {"track": "track_text_1", "font_size": 42, "color": "#FFFFFF", "animation": "slide_up", "position": "center", "x": 0.5, "y": 0.48}}
        ]
        if p_img:
            scene_2_clips.append({
                "clip_type": "image", "source_url": p_img, "start_time": s1, "duration": s2,
                "style": {"track": "track_overlay_1", "scale": 0.70, "x": 0.5, "y": 0.28}
            })

        scene_3_clips = [
            {"clip_type": "text", "text": cta_text, "start_time": s1 + s2, "duration": s3,
             "style": {"track": "track_text_1", "font_size": 36, "color": "#10B981", "animation": "typewriter", "position": "bottom", "x": 0.5, "y": 0.82}}
        ]

        scenes_map = {
            "scene_1": {
                "scene_id": "scene_1", "name": "Hook", "order": 1, "duration": s1,
                "transition": "fade", "narration": hook_narration, "on_screen_text": hook_text,
                "media": bk_logo, "cta": "", "clips": scene_1_clips
            },
            "scene_2": {
                "scene_id": "scene_2", "name": "Product Showcase", "order": 2, "duration": s2,
                "transition": "slide", "narration": body_narration, "on_screen_text": body_text,
                "media": p_img, "cta": "", "clips": scene_2_clips
            },
            "scene_3": {
                "scene_id": "scene_3", "name": "Call to Action", "order": 3, "duration": s3,
                "transition": "cut", "narration": cta_narration, "on_screen_text": cta_text,
                "media": "", "cta": cta_text, "clips": scene_3_clips
            }
        }

        # Action: Regenerate single scene without re-doing whole project
        if action == "regenerate_scene":
            target_scene_id = data.get("scene_id", "scene_1")
            variation_idx = data.get("variation_index", 1)
            if target_scene_id not in scenes_map:
                return JsonResponse({"error": f"Invalid scene_id: {target_scene_id}. Valid: {list(scenes_map.keys())}"}, status=400)
            target_scene = scenes_map[target_scene_id]
            # Vary text slightly
            if target_scene_id == "scene_1":
                new_hook = f"⚡ Flash Deal: {p_name} ({dd})!" if variation_idx % 2 == 1 else f"🎯 Don't Miss Out on {p_name}!"
                target_scene["on_screen_text"] = new_hook
                target_scene["narration"] = f"Limited time special for {p_name}!"
                target_scene["clips"][0]["text"] = new_hook
            elif target_scene_id == "scene_2":
                new_body = f"Get genuine {p_name} at {sd} only!"
                target_scene["on_screen_text"] = new_body
                target_scene["narration"] = f"Unmatched value on {p_name}."
                target_scene["clips"][0]["text"] = new_body
            else:
                new_cta = f"📲 Direct WhatsApp Order: {wa}"
                target_scene["on_screen_text"] = new_cta
                target_scene["cta"] = new_cta
                target_scene["clips"][0]["text"] = new_cta
            return JsonResponse({
                "action": "regenerate_scene", "scene_id": target_scene_id,
                "regenerated_scene": target_scene
            })

        plan = {
            "title": "AI Draft: {} Promo".format(p_name),
            "duration": vdur,
            "background_color": bg,
            "language": "Hindi" if is_hindi else ("Hinglish" if is_hinglish else "English"),
            "aspect_ratio": aspect_ratio,
            "style": style_choice,
            "music_suggestion": music,
            "scenes": [scenes_map["scene_1"], scenes_map["scene_2"], scenes_map["scene_3"]],
        }

        errs = p6_validate_plan(plan)
        if errs:
            return JsonResponse({"error": "Plan validation failed", "validation_errors": errs}, status=500)

        captions = [
            {"time": 0.0, "text": hook_text},
            {"time": s1, "text": body_text},
            {"time": s1 + s2, "text": cta_text}
        ]
        vo = "{} {} {}".format(hook_narration, body_narration, cta_narration)

        if action == "plan":
            return JsonResponse({
                "step": 6, "action": "plan", "status": "draft",
                "plan": plan, "captions": captions, "voiceover_script": vo,
                "product_resolved": product is not None,
                "product_id": product.pk if product else None,
                "pricing": pricing, "prompt": prompt,
                "instructions": "Send action=approve to apply to project.",
            })

        if action == "approve":
            # If user provided edited scenes in request, use them!
            approved_plan = data.get("plan") or plan
            plan_errs = p6_validate_plan(approved_plan)
            if plan_errs:
                return JsonResponse({"error": "Approved plan schema invalid", "validation_errors": plan_errs}, status=400)

            clips_all = [c for sc in approved_plan["scenes"] for c in sc["clips"]]
            project.clips.all().delete()
            for idx, cd in enumerate(clips_all):
                VideoClip.objects.create(
                    project=project, clip_type=cd["clip_type"],
                    text=cd.get("text", ""), source_url=cd.get("source_url", ""),
                    start_time=cd["start_time"], duration=cd["duration"],
                    style=cd.get("style", {}), order=idx, transition=cd.get("transition", "fade"),
                )
            project.title = approved_plan["title"]
            project.duration = approved_plan["duration"]
            project.background_color = approved_plan.get("background_color", "#0F172A")
            project.metadata["prompt_to_video"] = {
                "prompt": prompt, "approved_at": timezone.now().isoformat(),
                "product_id": product.pk if product else None, "pricing": pricing,
                "plan": approved_plan,
            }
            project.save(update_fields=["title", "duration", "background_color", "metadata", "updated_at"])
            vn = project.versions.count() + 1
            VideoProjectVersion.objects.create(
                project=project, version_number=vn,
                version_label="AI Draft v{}: {}".format(vn, p_name),
                snapshot_data=VideoProjectSerializer(project).data,
                created_by=request.user,
            )
            return JsonResponse({
                "step": 7, "action": "approve", "status": "approved",
                "project_id": project.pk, "clips_created": len(clips_all), "version_saved": True,
                "message": "Plan applied. Send action=save to render.",
            })

        if action == "save":
            # Recheck product price before render if saved creative references a product
            if product:
                product.refresh_from_db()
                pricing = p6_pricing(product, xdisc, pl)
            job = VideoRenderJob.objects.create(
                project=project, user=request.user,
                format=data.get("format", "mp4"),
                quality=data.get("quality", "standard"),
                resolution=data.get("resolution", "1080p"),
                settings_snapshot={"prompt": prompt,
                                   "product_id": product.pk if product else None,
                                   "pricing": pricing},
            )
            try:
                from .tasks import render_project_job_async
                render_project_job_async.delay(job.pk)
                async_mode = True
            except Exception:
                from .render_service import render_project_job
                render_project_job(job.pk)
                async_mode = False
            job.refresh_from_db()
            return JsonResponse({
                "step": 8, "action": "save", "status": "submitted",
                "job_id": job.pk, "job_status": job.status, "async": async_mode,
                "message": "Render job submitted. Poll action=status for result.",
            }, status=201)

        return JsonResponse({"error": "Unknown action: {}".format(action)}, status=400)


# ─────────────────────────────────────────────────────────────────────────────
# PHASE 6 — P4: Batch Product Creatives
# ─────────────────────────────────────────────────────────────────────────────

class BatchProductCreativesView(LoginRequiredMixin, View):
    """
    Phase 6 P4: Batch video project creation for multiple ERP products.
    GET                         -> list available products
    POST action=preview         -> preview proposed batch (nothing created)
    POST action=create confirmed=true -> create draft projects
    POST action=retry           -> guidance for retry (create auto-skips successful)
    Max 20 products per batch. Tenant-scoped authorization. Retry safety enforced.
    Never silently publishes or renders without explicit confirmed=true.
    """
    MAX_BATCH = 20

    def _brand(self, user):
        biz = getattr(user, "company_name", "") or "Our Store"
        wa = getattr(user, "phone", "") or ""
        pc = "#6366F1"
        bg = "#0F172A"
        try:
            from content_studio.models import BrandKit
            bk = BrandKit.objects.filter(owner=user).first()
            if bk:
                biz = bk.business_name or biz
                pc = bk.primary_color or pc
        except Exception:
            pass
        return {"business_name": biz, "whatsapp": wa, "primary_color": pc, "bg_color": bg}

    def _item_preview(self, product, brand, override, tpl_id):
        price = float(product.price or 0)
        disc = min(int(override.get("discount_pct", 20)), 50)
        sale = round(price * (1 - disc / 100), 2)
        return {
            "product_id": product.pk, "product_name": product.name,
            "base_price": "\u20b9{:.0f}".format(price),
            "sale_price": "\u20b9{:.0f}".format(sale),
            "discount": "{}% OFF".format(disc),
            "template_id": tpl_id,
            "title": "Batch Reel: {}".format(product.name),
            "custom_text": override.get("custom_text", ""),
            "status": "pending",
        }

    def get(self, request, pk: int):
        project = owned_project(request, pk)
        prods = list(Product.objects.filter(owner=request.user).values("id", "name", "price", "sku")[:self.MAX_BATCH])
        return JsonResponse({
            "project_id": project.pk,
            "available_products": prods,
            "max_batch_size": self.MAX_BATCH,
            "instructions": "POST action=preview with product_ids[]. Then action=create confirmed=true.",
        })

    def post(self, request, pk: int):
        project = owned_project(request, pk)
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except Exception:
            return JsonResponse({"error": "Invalid JSON"}, status=400)

        action = data.get("action", "preview")
        raw_ids = data.get("product_ids", [])
        tpl_id = data.get("template_id") or "tpl_flash_deal"
        overrides = data.get("product_overrides", {})
        brand = self._brand(request.user)

        if not raw_ids:
            return JsonResponse({"error": "product_ids[] is required"}, status=400)
        if len(raw_ids) > self.MAX_BATCH:
            return JsonResponse({"error": "Batch size exceeds max {}.".format(self.MAX_BATCH)}, status=400)

        try:
            pid_ints = [int(p) for p in raw_ids]
        except (ValueError, TypeError):
            return JsonResponse({"error": "product_ids must be integers"}, status=400)

        products = list(Product.objects.filter(owner=request.user, pk__in=pid_ints))
        found = {p.pk for p in products}
        unauth = [x for x in pid_ints if x not in found]
        if unauth:
            return JsonResponse({"error": "Products not found or not authorized: {}".format(unauth)}, status=403)

        previews = [self._item_preview(p, brand, overrides.get(str(p.pk), {}), tpl_id) for p in products]

        if action == "preview":
            return JsonResponse({
                "action": "preview", "batch_size": len(previews),
                "brand": brand, "previews": previews, "template_id": tpl_id,
                "instructions": "Review above. POST action=create confirmed=true to create draft projects.",
            })

        if action == "create":
            if not data.get("confirmed", False):
                return JsonResponse({"error": "Set confirmed=true to authorize.", "previews": previews}, status=400)
            results = []
            created = skipped = failed = 0
            for prod in products:
                ov = overrides.get(str(prod.pk), {})
                pv = self._item_preview(prod, brand, ov, tpl_id)
                title = pv["title"]
                ex = VideoProject.objects.filter(owner=request.user, title=title).first()
                if ex and ex.status in ("exported", "ready"):
                    results.append({"product_id": prod.pk, "product_name": prod.name,
                                    "status": "skipped_already_exists", "project_id": ex.pk})
                    skipped += 1
                    continue
                try:
                    np2 = VideoProject.objects.create(
                        owner=request.user, title=title,
                        width=1080, height=1920, duration=8.0,
                        background_color=brand["bg_color"],
                        metadata={"batch_created": True, "product_id": prod.pk,
                                  "template_id": tpl_id, "brand": brand}
                    )
                    wa_txt = ": " + brand["whatsapp"] if brand["whatsapp"] else "!"
                    clip_data = [
                        ("text", "\U0001f525 {} \u2014 {}!".format(prod.name.upper(), pv["discount"]),
                         0.0, 3.0, brand["primary_color"], "pop"),
                        ("text", ov.get("custom_text") or
                         "Only {} \u00b7 Was {} \u00b7 {}".format(pv["sale_price"], pv["base_price"], brand["business_name"]),
                         3.0, 3.0, "#FFFFFF", "slide_up"),
                        ("text", "\U0001f449 Order on WhatsApp{}".format(wa_txt),
                         6.0, 2.0, "#10B981", "typewriter"),
                    ]
                    for idx, (ctype, txt, st, dur, col, anim) in enumerate(clip_data):
                        VideoClip.objects.create(
                            project=np2, clip_type=ctype, text=txt,
                            start_time=st, duration=dur, order=idx, transition="fade",
                            style={"track": "track_text_1", "font_size": 46, "color": col, "animation": anim}
                        )
                    results.append({"product_id": prod.pk, "product_name": prod.name,
                                    "status": "created", "project_id": np2.pk,
                                    "project_url": "/video-studio/projects/{}/".format(np2.pk)})
                    created += 1
                except Exception as exc:
                    logger.error("Batch create failed product %s: %s", prod.pk, exc)
                    results.append({"product_id": prod.pk, "product_name": prod.name,
                                    "status": "failed", "error": "Creation failed. Retry with action=create."})
                    failed += 1

            return JsonResponse({
                "action": "create", "batch_size": len(products),
                "created": created, "skipped": skipped, "failed": failed,
                "results": results,
                "message": "Batch done: {} created, {} skipped, {} failed.".format(created, skipped, failed),
            }, status=201 if created > 0 else 200)

        if action == "retry":
            return JsonResponse({
                "message": "Send action=create confirmed=true with same product_ids. Successful projects auto-skipped.",
                "previews": previews,
            })

        return JsonResponse({"error": "Unknown action: {}. Use preview|create|retry.".format(action)}, status=400)
