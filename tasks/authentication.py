from functools import wraps

from .exceptions import error
from .jwt import decode_token
from .models import UserEntity


def jwt_required(view=None, *, allow_incomplete=False):
    def decorator(protected_view):
        @wraps(protected_view)
        def wrapped(request, *args, **kwargs):
            authorization = request.headers.get("Authorization", "")
            parts = authorization.split(" ", 1)
            if len(parts) != 2 or parts[0].lower() != "bearer":
                return error("توکن احراز هویت ارسال نشده یا معتبر نیست", 401)
            payload = decode_token(parts[1])
            if not payload or payload.get("typ", "access") != "access":
                return error("توکن احراز هویت نامعتبر یا منقضی شده است", 401)
            try:
                request.current_user = UserEntity.objects.get(uuid=payload["sub"])
            except (UserEntity.DoesNotExist, KeyError):
                return error("کاربر مرتبط با توکن پیدا نشد", 401)
            if payload.get("tv", 0) != request.current_user.token_version:
                return error("توکن احراز هویت نامعتبر یا منقضی شده است", 401)
            if not allow_incomplete and not request.current_user.has_recovery_information:
                return error("ابتدا اطلاعات بازیابی حساب را تکمیل کنید", 403)
            return protected_view(request, *args, **kwargs)

        return wrapped

    if view is not None:
        return decorator(view)
    return decorator
