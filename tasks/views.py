import hashlib
from datetime import timedelta

from django.contrib.auth.hashers import check_password, make_password
from django.db import IntegrityError, transaction
from django.db.models import Case, Value, When
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .authentication import jwt_required
from .exceptions import error
from .jalali import gregorian_to_jalali
from .jwt import create_recovery_token, create_token, decode_token
from .models import RecoveryAttempt, SECURITY_QUESTIONS, TaskEntity, TaskPriority, UserEntity
from .serializers import task_data, user_data


RECOVERY_FAILURE_MESSAGE = "بازیابی گذرواژه انجام نشد."
RECOVERY_ATTEMPT_LIMIT = 5
RECOVERY_WINDOW = timedelta(minutes=15)


def success(result=None, status_code=200):
    data = {"ok": True}
    if result is not None:
        data["result"] = result
    return Response(data, status=status_code)


def body(request):
    return request.data if isinstance(request.data, dict) else None


def required_text(data, field, minimum=1, maximum=None):
    value = data.get(field)
    if not isinstance(value, str) or not value.strip():
        return None, f"یکی از فیلدهای واردشده خالی است / مقدار {field} خالی است"
    value = value.strip()
    if len(value) < minimum:
        return None, f"مقدار {field} باید حداقل {minimum} کاراکتر باشد"
    if maximum and len(value) > maximum:
        return None, f"مقدار {field} نمی‌تواند بیشتر از {maximum} کاراکتر باشد"
    return value, None


def validate_password(data, current_password=None):
    password, message = required_text(data, "newPassword", 6, 128)
    if message:
        return None, message
    confirmation, message = required_text(data, "newPasswordConfirmation", 6, 128)
    if message:
        return None, message
    if password != confirmation:
        return None, "تکرار گذرواژه با گذرواژهٔ جدید یکسان نیست"
    if current_password is not None and check_password(password, current_password):
        return None, "گذرواژهٔ جدید نباید با گذرواژهٔ فعلی یکسان باشد"
    return password, None


def validate_date_of_birth(data, field="dateOfBirth"):
    raw_value = data.get(field)
    if not isinstance(raw_value, str) or not raw_value.strip():
        return None, "تاریخ تولد الزامی است"
    value = parse_date(raw_value.strip())
    if value is None:
        return None, "تاریخ تولد معتبر نیست"
    if value > timezone.localdate():
        return None, "تاریخ تولد نمی‌تواند در آینده باشد"
    return value, None


def validate_recovery_information(data):
    date_of_birth, message = validate_date_of_birth(data)
    if message:
        return None, message
    question, message = required_text(data, "securityQuestion", 1, 32)
    if message:
        return None, message
    allowed_questions = {key for key, _ in SECURITY_QUESTIONS}
    if question not in allowed_questions:
        return None, "پرسش امنیتی انتخاب‌شده معتبر نیست"
    answer, message = required_text(data, "securityAnswer", 1, 1000)
    if message:
        return None, message
    if len(answer.split()) < 3:
        return None, "پاسخ پرسش امنیتی باید دست‌کم سه واژه داشته باشد"
    return {
        "date_of_birth": date_of_birth,
        "security_question": question,
        "security_answer": answer,
    }, None


def recovery_info_data(user):
    result = {"username": user.username, "recoveryComplete": user.has_recovery_information}
    if user.date_of_birth:
        year, month, day = gregorian_to_jalali(user.date_of_birth)
        result.update(
            {
                "dateOfBirth": user.date_of_birth.isoformat(),
                "dateOfBirthJalali": f"{year:04d}/{month:02d}/{day:02d}",
            }
        )
    return result


@api_view(["POST"])
def register(request):
    data = body(request)
    if data is None:
        return error("بدنهٔ درخواست باید یک شیء JSON باشد")
    username, message = required_text(data, "username", 3, 150)
    if message:
        return error(message)
    password, message = required_text(data, "password", 6, 128)
    if message:
        return error(message)
    recovery_information, message = validate_recovery_information(data)
    if message:
        return error(message)
    if UserEntity.objects.filter(username__iexact=username).exists():
        return error("این نام کاربری قبلاً ثبت شده است")
    try:
        user = UserEntity.objects.create(
            username=username,
            password=make_password(password),
            date_of_birth=recovery_information["date_of_birth"],
            security_question=recovery_information["security_question"],
            security_answer=make_password(recovery_information["security_answer"]),
        )
    except IntegrityError:
        return error("این نام کاربری قبلاً ثبت شده است")
    return success({"user": user_data(user), "token": create_token(user)}, 201)


@api_view(["POST"])
def login(request):
    data = body(request)
    if data is None:
        return error("بدنهٔ درخواست باید یک شیء JSON باشد")
    username, message = required_text(data, "username", 1, 150)
    if message:
        return error(message)
    password, message = required_text(data, "password", 1, 128)
    if message:
        return error(message)
    try:
        user = UserEntity.objects.get(username__iexact=username)
    except UserEntity.DoesNotExist:
        return error("نام کاربری یا گذرواژه نادرست است", 401)
    if not check_password(password, user.password):
        return error("نام کاربری یا گذرواژه نادرست است", 401)
    return success({"user": user_data(user), "token": create_token(user)})


@api_view(["GET"])
@jwt_required
def me(request):
    return success(user_data(request.current_user))


@api_view(["GET", "PUT"])
@jwt_required(allow_incomplete=True)
def recovery_information(request):
    if request.method == "GET":
        return success(recovery_info_data(request.current_user))
    if request.current_user.has_recovery_information:
        return error("اطلاعات بازیابی این حساب پیش‌تر تکمیل شده است")
    data = body(request)
    if data is None:
        return error("بدنهٔ درخواست باید یک شیء JSON باشد")
    values, message = validate_recovery_information(data)
    if message:
        return error(message)
    request.current_user.date_of_birth = values["date_of_birth"]
    request.current_user.security_question = values["security_question"]
    request.current_user.security_answer = make_password(values["security_answer"])
    request.current_user.save(update_fields=["date_of_birth", "security_question", "security_answer"])
    return success({"user": user_data(request.current_user)})


def recovery_attempt_fingerprint(request, username):
    client_ip = request.META.get("REMOTE_ADDR", "")
    source = f"{username.casefold()}:{client_ip}".encode()
    return hashlib.sha256(source).hexdigest()


def recovery_attempt_is_locked(fingerprint):
    attempt = RecoveryAttempt.objects.filter(fingerprint=fingerprint).first()
    return bool(attempt and attempt.locked_until and attempt.locked_until > timezone.now())


def record_failed_recovery_attempt(fingerprint):
    now = timezone.now()
    with transaction.atomic():
        attempt, _ = RecoveryAttempt.objects.select_for_update().get_or_create(fingerprint=fingerprint)
        if now - attempt.window_started_at >= RECOVERY_WINDOW:
            attempt.failed_attempts = 0
            attempt.window_started_at = now
            attempt.locked_until = None
        attempt.failed_attempts += 1
        if attempt.failed_attempts >= RECOVERY_ATTEMPT_LIMIT:
            attempt.locked_until = now + RECOVERY_WINDOW
        attempt.save(update_fields=["failed_attempts", "window_started_at", "locked_until"])


@api_view(["POST"])
def verify_password_recovery(request):
    data = body(request)
    if data is None:
        return error("بدنهٔ درخواست باید یک شیء JSON باشد")
    username, message = required_text(data, "username", 1, 150)
    if message:
        return error(message)
    fingerprint = recovery_attempt_fingerprint(request, username)
    if recovery_attempt_is_locked(fingerprint):
        return error(RECOVERY_FAILURE_MESSAGE)

    date_of_birth, _ = validate_date_of_birth(data)
    answer = data.get("securityAnswer")
    user = UserEntity.objects.filter(username__iexact=username).first()
    verified = bool(
        user
        and user.has_recovery_information
        and date_of_birth
        and isinstance(answer, str)
        and answer.strip()
        and user.date_of_birth == date_of_birth
        and check_password(answer.strip(), user.security_answer)
    )
    if not verified:
        record_failed_recovery_attempt(fingerprint)
        return error(RECOVERY_FAILURE_MESSAGE)
    RecoveryAttempt.objects.filter(fingerprint=fingerprint).delete()
    return success({"recoveryToken": create_recovery_token(user)})


@api_view(["POST"])
def reset_recovered_password(request):
    data = body(request)
    if data is None:
        return error("بدنهٔ درخواست باید یک شیء JSON باشد")
    recovery_token, message = required_text(data, "recoveryToken", 1)
    if message:
        return error(RECOVERY_FAILURE_MESSAGE)
    payload = decode_token(recovery_token)
    if not payload or payload.get("typ") != "recovery":
        return error(RECOVERY_FAILURE_MESSAGE)
    try:
        user = UserEntity.objects.get(uuid=payload["sub"])
    except (UserEntity.DoesNotExist, KeyError):
        return error(RECOVERY_FAILURE_MESSAGE)
    if payload.get("tv") != user.token_version:
        return error(RECOVERY_FAILURE_MESSAGE)
    password, message = validate_password(data, user.password)
    if message:
        return error(message)
    with transaction.atomic():
        user = UserEntity.objects.select_for_update().get(pk=user.pk)
        if payload.get("tv") != user.token_version:
            return error(RECOVERY_FAILURE_MESSAGE)
        user.password = make_password(password)
        user.token_version += 1
        user.save(update_fields=["password", "token_version"])
    return success({"message": "گذرواژه با موفقیت تغییر کرد. اکنون وارد حساب شوید."})


@api_view(["POST"])
@jwt_required
def change_password(request):
    data = body(request)
    if data is None:
        return error("بدنهٔ درخواست باید یک شیء JSON باشد")
    current_password, message = required_text(data, "currentPassword", 1, 128)
    if message:
        return error(message)
    user = request.current_user
    if not check_password(current_password, user.password):
        return error("گذرواژهٔ فعلی نادرست است")
    password, message = validate_password(data, user.password)
    if message:
        return error(message)
    with transaction.atomic():
        user = UserEntity.objects.select_for_update().get(pk=user.pk)
        if not check_password(current_password, user.password):
            return error("گذرواژهٔ فعلی نادرست است")
        user.password = make_password(password)
        user.token_version += 1
        user.save(update_fields=["password", "token_version"])
    return success({"message": "گذرواژه با موفقیت تغییر کرد. دوباره وارد حساب شوید."})


def validate_task_values(data, *, user, partial=False, current_task=None):
    values = {}
    if not partial or "title" in data:
        title, message = required_text(data, "title", 1, 255)
        if message:
            return None, message
        duplicates = TaskEntity.objects.filter(user=user, title=title)
        if current_task:
            duplicates = duplicates.exclude(pk=current_task.pk)
        if duplicates.exists():
            return None, "شما پیش‌تر کاری با این عنوان ساخته‌اید"
        values["title"] = title
    if "description" in data:
        description = data["description"]
        if description is not None and not isinstance(description, str):
            return None, "مقدار description باید متن یا null باشد"
        if isinstance(description, str) and len(description) > 5000:
            return None, "مقدار description نمی‌تواند بیشتر از 5000 کاراکتر باشد"
        values["description"] = description.strip() if isinstance(description, str) else None
    elif not partial:
        values["description"] = None
    if "priority" in data:
        if data["priority"] not in TaskPriority.values:
            return None, "اولویت باید کم، متوسط یا زیاد باشد"
        values["priority"] = data["priority"]
    if not values:
        return None, "حداقل یکی از فیلدهای قابل ویرایش را وارد کنید"
    return values, None


def get_owned_task(task_id, user):
    # Scope the lookup to the authenticated owner. Returning the same 404
    # response for missing and foreign tasks avoids disclosing task existence.
    try:
        task = TaskEntity.objects.get(task_id=task_id, user=user)
    except TaskEntity.DoesNotExist:
        return None, error("کار درخواستی پیدا نشد", 404)
    return task, None


def task_queryset(request):
    queryset = TaskEntity.objects.filter(user=request.current_user)
    search = request.query_params.get("search", "").strip()
    if search:
        queryset = queryset.filter(title__icontains=search)
    priority_order = Case(
        When(priority=TaskPriority.HIGH, then=Value(0)),
        When(priority=TaskPriority.MEDIUM, then=Value(1)),
        default=Value(2),
    )
    return queryset.order_by(priority_order, "status", "-created_at", "-pk"), None


@api_view(["GET", "POST"])
@jwt_required
def tasks(request):
    if request.method == "GET":
        queryset, message = task_queryset(request)
        if message:
            return error(message)
        return success([task_data(task) for task in queryset])
    data = body(request)
    if data is None:
        return error("بدنهٔ درخواست باید یک شیء JSON باشد")
    values, message = validate_task_values(data, user=request.current_user)
    if message:
        return error(message)
    try:
        task = TaskEntity.objects.create(user=request.current_user, status=False, **values)
    except IntegrityError:
        return error("شما پیش‌تر کاری با این عنوان ساخته‌اید")
    return success(task_data(task), 201)


@api_view(["PUT", "PATCH", "DELETE"])
@jwt_required
def task_detail(request, task_id):
    task, response = get_owned_task(task_id, request.current_user)
    if response:
        return response
    if request.method == "DELETE":
        data = body(request)
        if not data or data.get("confirm") is not True:
            return error("برای حذف دائمی، تأیید صریح لازم است")
        task.delete()
        return success({"message": "کار برای همیشه حذف شد"})
    data = body(request)
    if data is None:
        return error("بدنهٔ درخواست باید یک شیء JSON باشد")
    values, message = validate_task_values(
        data, user=request.current_user, partial=request.method == "PATCH", current_task=task
    )
    if message:
        return error(message)
    for field, value in values.items():
        setattr(task, field, value)
    try:
        task.save(update_fields=list(values))
    except IntegrityError:
        return error("شما پیش‌تر کاری با این عنوان ساخته‌اید")
    return success(task_data(task))


@api_view(["PATCH"])
@jwt_required
def task_status(request, task_id):
    task, response = get_owned_task(task_id, request.current_user)
    if response:
        return response
    data = body(request)
    if data is None or not isinstance(data.get("status"), bool):
        return error("فیلد status باید true یا false باشد")
    task.status = data["status"]
    task.save(update_fields=["status"])
    return success(task_data(task))
