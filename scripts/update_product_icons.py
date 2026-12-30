import pathlib

# Update product_detail.html
p1 = pathlib.Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\commerce\templates\commerce\product_detail.html")
c1 = p1.read_text(encoding="utf-8")
c1 = c1.replace('>Edit<', '><i class="bi bi-pencil me-1"></i>Edit<')
c1 = c1.replace('>Back<', '><i class="bi bi-arrow-left me-1"></i>Back<')
p1.write_text(c1, encoding="utf-8")

# Update add_product.html
p2 = pathlib.Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\commerce\templates\commerce\add_product.html")
c2 = p2.read_text(encoding="utf-8")
c2 = c2.replace('>Add Category<', '><i class="bi bi-tags me-1"></i>Add Category<')
c2 = c2.replace('>Products<', '><i class="bi bi-boxes me-1"></i>Products<')
c2 = c2.replace('>Shortcuts<', '><i class="bi bi-keyboard me-1"></i>Shortcuts<')
c2 = c2.replace('>Back<', '><i class="bi bi-arrow-left me-1"></i>Back<')
c2 = c2.replace('>Save<', '><i class="bi bi-check-lg me-1"></i>Save<')
p2.write_text(c2, encoding="utf-8")

print("Updated product templates with icons")

