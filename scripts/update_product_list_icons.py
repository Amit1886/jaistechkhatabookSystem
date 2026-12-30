import pathlib

p = pathlib.Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\commerce\templates\commerce\product_list.html")
c = p.read_text(encoding="utf-8")
c = c.replace('<h3>Product List</h3>', '<h3>Item (Product) Master</h3>')
c = c.replace('Add Product</a>', '<i class="bi bi-plus-lg me-1"></i>Add Item</a>')
c = c.replace('Bulk Upload</a>', '<i class="bi bi-file-earmark-arrow-up me-1"></i>Bulk Upload</a>')
c = c.replace('>Print<', '><i class="bi bi-printer me-1"></i>Print<')
c = c.replace('>Excel<', '><i class="bi bi-file-earmark-excel me-1"></i>Excel<')
c = c.replace('>PDF<', '><i class="bi bi-file-earmark-pdf me-1"></i>PDF<')
c = c.replace('>Apply<', '><i class="bi bi-funnel me-1"></i>Apply<')
c = c.replace('>Reset<', '><i class="bi bi-arrow-counterclockwise me-1"></i>Reset<')
p.write_text(c, encoding="utf-8")
print("Updated product_list.html toolbar")

