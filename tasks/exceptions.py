from datetime import datetime, timezone

from rest_framework.response import Response
from rest_framework.views import exception_handler


def timestamp():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def error(message, status_code=400):
    return Response({"ok": False, "message": message, "timestamp": timestamp()}, status=status_code)


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return error("خطای غیرمنتظره‌ای رخ داد", 500)
    if response.status_code == 404:
        message = "منبع درخواستی پیدا نشد"
    elif response.status_code == 405:
        message = "این روش درخواست مجاز نیست"
    elif response.status_code == 403:
        message = "دسترسی به این بخش مجاز نیست"
    else:
        message = "درخواست نامعتبر است"
    return error(message, response.status_code)
