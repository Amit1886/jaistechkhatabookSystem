import pathlib

p = pathlib.Path('core/templatetags/enterprise_navigation.py')
src = p.read_text(encoding='utf-8')
src = src.replace('"crm:deals"', '"crm:deals_list"')
src = src.replace('"enterprise_control:enterprise-dashboard-api"', '"/api/enterprise/dashboard/"')
p.write_text(src, encoding='utf-8')
print("Successfully fixed enterprise_navigation.py")

