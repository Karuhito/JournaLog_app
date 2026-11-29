from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import CustomUser

# UserAdminを使い、管理画面でもパスワードのハッシュ化・ハッシュ非表示を保証する
admin.site.register(CustomUser, UserAdmin)
