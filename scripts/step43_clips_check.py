import sys, os
sys.path.insert(0, r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
import django
django.setup()

from video_studio.models import VideoProject, VideoClip

vp16 = VideoProject.objects.get(id=16)
clips = list(vp16.clips.all().order_by("id"))
print(f"Video 16 total clips: {len(clips)}")
for c in clips:
    print(f"  id={c.id} type={getattr(c,'clip_type','?')} dur={c.duration} created={getattr(c,'created_at','?')}")

# Check if any extra clip was created during testing
print("\nAll clips ordered by ID:")
all_clips = VideoClip.objects.filter(project=vp16).order_by("id")
for c in all_clips:
    print(f"  id={c.id} type={getattr(c,'clip_type','?')} dur={c.duration} text={str(getattr(c,'text',''))[:50]}")

