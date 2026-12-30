import pathlib

# Update category_confirm_delete.html
p1 = pathlib.Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\commerce\templates\commerce\category_confirm_delete.html")
c1 = p1.read_text(encoding="utf-8")
c1 = c1.replace('>Back<', '><i class="bi bi-arrow-left me-1"></i>Back<')
c1 = c1.replace('>Cancel<', '><i class="bi bi-x-circle me-1"></i>Cancel<')
c1 = c1.replace('>Delete<', '><i class="bi bi-trash me-1"></i>Delete<')
p1.write_text(c1, encoding="utf-8")

# Update edit_category.html
p2 = pathlib.Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\commerce\templates\commerce\edit_category.html")
c2 = p2.read_text(encoding="utf-8")
c2 = c2.replace('>Back<', '><i class="bi bi-arrow-left me-1"></i>Back<')
c2 = c2.replace('>Cancel<', '><i class="bi bi-x-circle me-1"></i>Cancel<')
c2 = c2.replace('>Save<', '><i class="bi bi-check-lg me-1"></i>Save<')
p2.write_text(c2, encoding="utf-8")

print("Updated category delete and edit templates with icons")

