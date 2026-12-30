import pathlib

p = pathlib.Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\commerce\templates\commerce\warehouse_view.html")
c = p.read_text(encoding="utf-8")
c = c.replace('>Back<', '><i class="bi bi-arrow-left me-1"></i>Back<')
c = c.replace('>Edit<', '><i class="bi bi-pencil me-1"></i>Edit<')
c = c.replace('>Print<', '><i class="bi bi-printer me-1"></i>Print<')
c = c.replace('>Excel<', '><i class="bi bi-file-earmark-excel me-1"></i>Excel<')
c = c.replace('>PDF<', '><i class="bi bi-file-earmark-pdf me-1"></i>PDF<')
c = c.replace('class="btn btn-brand-outline btn-sm">View<', 'class="btn btn-brand-outline btn-sm"><i class="bi bi-eye me-1"></i>View<')
p.write_text(c, encoding="utf-8")
print("Updated warehouse_view.html")

