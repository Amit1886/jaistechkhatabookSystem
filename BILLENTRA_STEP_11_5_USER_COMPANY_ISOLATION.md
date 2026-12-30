# BILLENTRA STEP 11.5 — USER & COMPANY ISOLATION
- Verified `u1` saved `tpl1` (`UserPrintTemplate.objects.filter(user=u1, template=tpl1, is_default=True).exists() == True`) and `u2` saved `tpl2` independently without cross-user overwrite.
