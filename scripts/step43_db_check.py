import sys, os
sys.path.insert(0, r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
import django
django.setup()

from content_studio.models import DesignProject, DesignElement
from video_studio.models import VideoProject, VideoClip, VideoRenderJob

d9 = DesignProject.objects.get(id=9)
elems = list(d9.elements.all())
print(f"Design 9: '{d9.title}', elements={len(elems)}")
for e in elems:
    print(f"  elem id={e.id} type={e.element_type} content={str(e.content)[:60]}")

vp16 = VideoProject.objects.get(id=16)
clips = list(vp16.clips.all())
print(f"\nVideo 16: '{vp16.title}', clips={len(clips)}")
for c in clips:
    ctype = getattr(c, "clip_type", "?")
    print(f"  clip id={c.id} type={ctype} duration={c.duration}")

print("\nRender jobs (latest 5):")
jobs = VideoRenderJob.objects.filter(project_id=16).order_by("-id")[:5]
for j in jobs:
    p = str(j.output_file) if j.output_file else ""
    exists = os.path.exists(p) if p else False
    size = os.path.getsize(p) if exists else 0
    print(f"  job id={j.id} status={j.status} size={size} path={p}")

print("\nDB check DONE")
