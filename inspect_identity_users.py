from django.contrib.auth import get_user_model

User = get_user_model()

for pk in (2, 5):
    user = User.objects.filter(pk=pk).first()
    if user:
        print(
            f"ID={user.pk}",
            f"username={user.username!r}",
            f"email={user.email!r}",
            f"active={user.is_active}",
            f"staff={user.is_staff}",
            f"superuser={user.is_superuser}",
        )
    else:
        print(f"ID={pk}: NOT FOUND")
