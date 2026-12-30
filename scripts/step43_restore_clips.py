import sys, os
sys.path.insert(0, r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
import django
django.setup()

from video_studio.models import VideoProject, VideoClip

# Clip 2900 was created at 07:43:09 (later than the original 4 clips at 07:43:07)
# It's a duplicate of clip 2904 (same text, same duration)
# Original 4 clips: 2904, 2905, 2906, 2907

clip_to_remove = VideoClip.objects.filter(id=2900).first()
if clip_to_remove:
    print(f"Removing duplicate clip id=2900 type={clip_to_remove.clip_type} dur={clip_to_remove.duration}")
    print(f"  text={str(getattr(clip_to_remove, 'text', ''))[:80]}")
    clip_to_remove.delete()
    print("Deleted.")
else:
    print("Clip 2900 not found (may have already been removed)")

# Verify final state
vp16 = VideoProject.objects.get(id=16)
remaining = list(vp16.clips.all().order_by("id"))
print(f"\nVideo 16 clips after removal: {len(remaining)}")
for c in remaining:
    print(f"  id={c.id} type={c.clip_type} dur={c.duration}")

assert len(remaining) == 4, f"Expected 4 clips, got {len(remaining)}"
print("\nState restored: 4 clips confirmed ✅")

