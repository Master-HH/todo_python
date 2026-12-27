from datetime import date

from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from rest_framework.test import APIClient

from .jwt import create_token
from .models import TaskEntity, UserEntity


class TaskPriorityTests(TestCase):
    def setUp(self):
        self.user = UserEntity.objects.create(
            username="owner",
            date_of_birth=date(1995, 5, 23),
            security_question="first_school",
            security_answer="test answer",
        )
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {create_token(self.user)}")
        self.task = TaskEntity.objects.create(user=self.user, title="اول", priority="high")
        self.url = f"/api/tasks/{self.task.pk}/"

    def test_create_without_priority_defaults_to_medium(self):
        response = self.client.post("/api/tasks/", {"title": "دوم"}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["result"]["priority"], "medium")
        self.assertEqual(TaskEntity.objects.get(title="دوم").priority, "medium")

    def test_create_and_list_each_priority(self):
        for priority in ("low", "medium", "high"):
            with self.subTest(priority=priority):
                data = {"title": priority, "priority": priority}
                response = self.client.post("/api/tasks/", data, format="json")
                self.assertEqual(response.status_code, 201)
                self.assertEqual(response.data["result"]["priority"], priority)
                tasks = self.client.get("/api/tasks/", {"search": priority}).data["result"]
                self.assertEqual([task["priority"] for task in tasks], [priority])

    def test_list_and_search_order_tasks_by_priority_then_status_and_recency(self):
        high_older = TaskEntity.objects.create(user=self.user, title="گزارش قدیمی", priority="high")
        high_newer = TaskEntity.objects.create(user=self.user, title="گزارش جدید", priority="high")
        high_done = TaskEntity.objects.create(
            user=self.user, title="گزارش انجام‌شده", priority="high", status=True
        )
        medium = TaskEntity.objects.create(user=self.user, title="گزارش متوسط", priority="medium")
        low = TaskEntity.objects.create(user=self.user, title="گزارش کم‌اولویت", priority="low")
        ordered_matches = [task.pk for task in (high_newer, high_older, high_done, medium, low)]

        for query, expected in (
            ({}, [*ordered_matches[:2], self.task.pk, *ordered_matches[2:]]),
            ({"search": "گزارش"}, ordered_matches),
        ):
            with self.subTest(query=query):
                response = self.client.get("/api/tasks/", query)
                self.assertEqual(response.status_code, 200)
                self.assertEqual([task["taskId"] for task in response.data["result"]], expected)

    def test_edit_priority_alone_and_with_title(self):
        response = self.client.patch(self.url, {"priority": "low"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.task.refresh_from_db()
        self.assertEqual(self.task.priority, "low")
        self.assertEqual(self.task.title, "اول")
        response = self.client.put(self.url, {"title": "دوم", "priority": "medium"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.task.refresh_from_db()
        self.assertEqual(self.task.priority, "medium")

    def test_other_updates_preserve_priority(self):
        for method, url, data in (
            (self.client.patch, self.url, {"description": "شرح"}),
            (self.client.put, self.url, {"title": "دوم"}),
            (self.client.patch, self.url + "status/", {"status": True}),
        ):
            with self.subTest(data=data):
                response = method(url, data, format="json")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data["result"]["priority"], "high")
                self.task.refresh_from_db()
                self.assertEqual(self.task.priority, "high")

    def test_invalid_priority_rejected_without_writing(self):
        for priority in ("", " ", None, "urgent", 1, False, [], {}):
            for method, url in (
                (self.client.post, "/api/tasks/"),
                (self.client.patch, self.url),
                (self.client.put, self.url),
            ):
                with self.subTest(priority=priority, method=method.__name__):
                    response = method(url, {"title": "دوم", "priority": priority}, format="json")
                    self.assertEqual(response.status_code, 400)
                    self.assertEqual(TaskEntity.objects.count(), 1)
                    self.task.refresh_from_db()
                    self.assertEqual((self.task.title, self.task.priority), ("اول", "high"))

    def test_other_users_priority_is_protected(self):
        other = UserEntity.objects.create(username="other")
        task = TaskEntity.objects.create(user=other, title="خصوصی")
        response = self.client.patch(f"/api/tasks/{task.pk}/", {"priority": "low"}, format="json")
        self.assertEqual(response.status_code, 404)
        task.refresh_from_db()
        self.assertEqual(task.priority, "medium")

    def test_database_rejects_invalid_priority(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            TaskEntity.objects.filter(pk=self.task.pk).update(priority="urgent")


class TaskPriorityMigrationTests(TransactionTestCase):
    def setUp(self):
        previous = [("tasks", "0003_remove_task_archiving")]
        self.target = [("tasks", "0004_task_priority")]
        executor = MigrationExecutor(connection)
        # Restore the latest schema even if preparing the legacy data fails.
        self.addCleanup(lambda: MigrationExecutor(connection).migrate(executor.loader.graph.leaf_nodes()))
        executor.migrate(previous)
        old_apps = executor.loader.project_state(previous).apps
        old_user = old_apps.get_model("tasks", "UserEntity")
        self.old_task = old_apps.get_model("tasks", "TaskEntity")
        recovery_info = {
            "date_of_birth": date(1995, 5, 23),
            "security_question": "first_school",
            "security_answer": "test answer",
        }
        self.first_owner = old_user.objects.create(username="first", **recovery_info)
        second_owner = old_user.objects.create(username="second", **recovery_info)
        self.owned_task = self.old_task.objects.create(
            user=self.first_owner, title="وظیفهٔ مشترک", description="شرح قبلی", status=True
        )
        self.other_task = self.old_task.objects.create(
            user=second_owner, title="وظیفهٔ مشترک", description=None, status=False
        )

    def test_existing_tasks_keep_their_data_and_receive_medium_priority(self):
        fields = ("task_id", "user_id", "title", "description", "status", "created_at")
        original_rows = list(self.old_task.objects.order_by("pk").values_list(*fields))

        updated_state = MigrationExecutor(connection).migrate(self.target)
        updated_task = updated_state.apps.get_model("tasks", "TaskEntity")

        self.assertEqual(
            list(updated_task.objects.order_by("pk").values_list(*fields, "priority")),
            [(*row, "medium") for row in original_rows],
        )

    def test_migrated_tasks_are_listed_and_editable_by_their_owner(self):
        MigrationExecutor(connection).migrate(self.target)
        owner = UserEntity.objects.get(pk=self.first_owner.pk)
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {create_token(owner)}")
        response = client.get("/api/tasks/", {"search": "مشترک"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [(task["taskId"], task["priority"]) for task in response.data["result"]],
            [(self.owned_task.pk, "medium")],
        )

        updated = client.patch(f"/api/tasks/{self.owned_task.pk}/", {"priority": "high"}, format="json")
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data["result"]["priority"], "high")
        self.assertEqual(TaskEntity.objects.get(pk=self.owned_task.pk).priority, "high")

        denied = client.patch(f"/api/tasks/{self.other_task.pk}/", {"priority": "low"}, format="json")
        self.assertEqual(denied.status_code, 404)
        self.assertEqual(TaskEntity.objects.get(pk=self.other_task.pk).priority, "medium")
