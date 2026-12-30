import os

path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\static\js\unified_export.js"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

old_func = """  function csvEscape(value) {
    const text = String(value ?? "");
    if (text.includes('"') || text.includes(",") || text.includes("\\n")) {
      return '"' + text.replaceAll('"', '""') + '"';
    }
    return text;
  }"""

new_func = """  function csvEscape(value) {
    let text = String(value ?? "");
    // Prevent formula injection in spreadsheet applications (=, +, -, @)
    if (/^[=+\\-@]/.test(text)) {
      text = "'" + text;
    }
    if (text.includes('"') || text.includes(",") || text.includes("\\n")) {
      return '"' + text.replaceAll('"', '""') + '"';
    }
    return text;
  }"""

if old_func in text:
    text = text.replace(old_func, new_func)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print("unified_export.js updated with CSV formula injection defense!")
else:
    print("old_func not found in unified_export.js")

