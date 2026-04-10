import os
import django

# Инициализация Django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ad_project.settings")
django.setup()

from django.contrib.auth.models import User

# Данные для админа
ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "admin123"
ADMIN_EMAIL = "admin@example.com"

try:
    # Попытка получить существующего пользователя
    admin = User.objects.get(username=ADMIN_USERNAME)
    admin.set_password(ADMIN_PASSWORD)
    admin.save()
    print(f"✅ Пароль для пользователя '{ADMIN_USERNAME}' успешно обновлен")
except User.DoesNotExist:
    # Создать нового суперпользователя
    admin = User.objects.create_superuser(
        username=ADMIN_USERNAME,
        email=ADMIN_EMAIL,
        password=ADMIN_PASSWORD
    )
    print(f"✅ Суперпользователь '{ADMIN_USERNAME}' успешно создан")

print(f"\n📋 ДАННЫЕ ДЛЯ ВХОДА В АДМИН ПАНЕЛЬ:")
print(f"   Логин:    {ADMIN_USERNAME}")
print(f"   Пароль:   {ADMIN_PASSWORD}")
print(f"   Email:    {ADMIN_EMAIL}")
print(f"\n🌐 URL админ панели: http://localhost:8000/admin")

