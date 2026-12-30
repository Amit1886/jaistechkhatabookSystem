path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\billing\templates\billing\history.html"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

text = text.replace("{% url 'billing:plans' %}", "{% url 'billing:choose_plan' %}")

with open(path, "w", encoding="utf-8") as f:
    f.write(text)

print("Updated history.html url")

