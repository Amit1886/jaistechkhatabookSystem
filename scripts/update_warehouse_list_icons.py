import pathlib

p = pathlib.Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\commerce\templates\commerce\warehouse_list.html")
c = p.read_text(encoding="utf-8")
c = c.replace('<h3>Warehouse List</h3>', '<h3>Material Centre (Warehouse) List</h3>')
c = c.replace('Locations and capacity', 'Manage storage locations, warehouses & material centres')
c = c.replace('Add Warehouse</a>', '<i class="bi bi-plus-lg me-1"></i>Add Material Centre</a>')
c = c.replace('>Print<', '><i class="bi bi-printer me-1"></i>Print<')
c = c.replace('>Excel<', '><i class="bi bi-file-earmark-excel me-1"></i>Excel<')
c = c.replace('>PDF<', '><i class="bi bi-file-earmark-pdf me-1"></i>PDF<')
c = c.replace('>Apply<', '><i class="bi bi-funnel me-1"></i>Apply<')
c = c.replace('>Reset<', '><i class="bi bi-arrow-counterclockwise me-1"></i>Reset<')
p.write_text(c, encoding="utf-8")
print("Updated warehouse_list.html toolbar")

