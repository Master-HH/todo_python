import uuid

from django.db import models


SECURITY_QUESTIONS = (
    ("first_school", "نام اولین مدرسهٔ شما چه بود؟"),
    ("childhood_friend", "نام یکی از دوستان دوران کودکی شما چه بود؟"),
    ("favorite_teacher", "نام معلم مورد علاقهٔ شما چه بود؟"),
)


class UserEntity(models.Model):
    user_id = models.BigAutoField(primary_key=True, db_column="userId")
    uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    username = models.CharField(max_length=150, unique=True)
    password = models.CharField(max_length=128)
    date_of_birth = models.DateField(null=True, blank=True)
    security_question = models.CharField(max_length=32, choices=SECURITY_QUESTIONS, null=True, blank=True)
    security_answer = models.CharField(max_length=128, null=True, blank=True)
    token_version = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "user_entity"

    def __str__(self):
        return self.username

    @property
    def has_recovery_information(self):
        return bool(self.date_of_birth and self.security_question and self.security_answer)


class TaskPriority(models.TextChoices):
    LOW = "low", "کم"
    MEDIUM = "medium", "متوسط"
    HIGH = "high", "زیاد"


class TaskEntity(models.Model):
    task_id = models.BigAutoField(primary_key=True, db_column="taskId")
    user = models.ForeignKey(UserEntity, on_delete=models.CASCADE, db_column="userId", related_name="tasks")
    title = models.CharField(max_length=255)
    description = models.TextField(null=True, blank=True)
    status = models.BooleanField(default=False)
    priority = models.CharField(max_length=6, choices=TaskPriority.choices, default=TaskPriority.MEDIUM)
    created_at = models.DateTimeField(auto_now_add=True, db_column="CreatedAt")

    class Meta:
        db_table = "task_entity"
        ordering = ["status", "-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "title"], name="unique_task_title_per_user"),
            models.CheckConstraint(condition=models.Q(priority__in=TaskPriority.values), name="valid_task_priority"),
        ]

    def __str__(self):
        return self.title


class RecoveryAttempt(models.Model):
    """Persistent, privacy-preserving throttle state for password recovery checks."""

    fingerprint = models.CharField(max_length=64, unique=True)
    failed_attempts = models.PositiveSmallIntegerField(default=0)
    window_started_at = models.DateTimeField(auto_now_add=True)
    locked_until = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "recovery_attempt"
