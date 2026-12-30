import os, re, sys, inspect
import django

os.environ['DJANGO_SETTINGS_MODULE'] = 'khatapro.settings'
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
django.setup()

from django.urls import get_resolver
from django.urls.resolvers import URLPattern, URLResolver

resolver = get_resolver()

entries = []

def extract_patterns(patterns, prefix=''):
    for p in patterns:
        if isinstance(p, URLPattern):
            full_pattern = prefix + str(p.pattern)
            url_name = p.name or ''
            callback = p.callback
            module = getattr(callback, '__module__', '')
            func_name = getattr(callback, '__name__', str(callback))
            
            # Inspect template if possible or infer
            template_path = 'N/A'
            source_file = ''
            try:
                source_file = inspect.getsourcefile(callback) or ''
                source = inspect.getsource(callback)
                # search for render(request, "template_path" ...
                m = re.search(r'render\(\s*request\s*,\s*["\']([^"\']+)["\']', source)
                if m:
                    template_path = m.group(1)
            except Exception:
                pass
            
            entries.append({
                'prefix': prefix,
                'pattern': full_pattern,
                'name': url_name,
                'module': module,
                'func': func_name,
                'template': template_path,
                'source_file': source_file,
            })
        elif isinstance(p, URLResolver):
            extract_patterns(p.url_patterns, prefix + str(p.pattern))

extract_patterns(resolver.url_patterns)

print(f"Total resolved URL patterns: {len(entries)}")

# Group by high-level portal / module
modules_summary = {}
for e in entries:
    mod = e['module'].split('.')[0] if e['module'] else 'root'
    modules_summary[mod] = modules_summary.get(mod, 0) + 1

for k, v in sorted(modules_summary.items(), key=lambda x: -x[1]):
    print(f"  {k}: {v} endpoints")

