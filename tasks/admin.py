from django.contrib import admin

from .models import TaskEntity, UserEntity

admin.site.register(UserEntity)
admin.site.register(TaskEntity)
