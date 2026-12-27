from django.urls import path

from . import views

urlpatterns = [
    path("auth/register/", views.register),
    path("auth/login/", views.login),
    path("auth/me/", views.me),
    path("auth/recovery-info/", views.recovery_information),
    path("auth/recover/verify/", views.verify_password_recovery),
    path("auth/recover/reset/", views.reset_recovered_password),
    path("auth/change-password/", views.change_password),
    path("tasks/", views.tasks),
    path("tasks/<int:task_id>/", views.task_detail),
    path("tasks/<int:task_id>/status/", views.task_status),
]
