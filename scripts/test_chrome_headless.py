import subprocess
import os

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
out_img = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\scripts\chrome_test.png"

html_file = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\scripts\test_sample.html"
with open(html_file, "w", encoding="utf-8") as f:
    f.write("""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><title>Test</title></head>
<body style="background:#1e1e2d; color:#fff; font-family:sans-serif; padding:40px;">
    <h1>Billentra Multilingual Browser Test</h1>
    <p>English: Welcome to Billentra ERP</p>
    <p>Hindi: बिलेंट्रा ईआरपी में आपका स्वागत है</p>
    <p>Marathi: बिलेंट्रा ईआरपी मध्ये आपले स्वागत आहे</p>
    <p>Gujarati: બિલેન્ટ્રા ઇઆરપી માં આપનું સ્વાગત છે</p>
</body>
</html>""")

cmd = [
    CHROME,
    "--headless=new",
    "--disable-gpu",
    "--no-sandbox",
    f"--screenshot={out_img}",
    "--window-size=1280,800",
    f"file:///{html_file.replace(os.sep, '/')}"
]

print("Running chrome screenshot...")
proc = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
print("Exit code:", proc.returncode)
if os.path.exists(out_img):
    print("Screenshot created successfully! Size:", os.path.getsize(out_img), "bytes")
else:
    print("Screenshot failed to create.")

