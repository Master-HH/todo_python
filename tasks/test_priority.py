from datetime import date

from django.db import IntegrityError, transaction
from django.test import TestCase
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
