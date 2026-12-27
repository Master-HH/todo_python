from datetime import date, timedelta

from django.contrib.auth.hashers import check_password, make_password
from django.db import IntegrityError
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .jalali import gregorian_to_jalali, jalali_to_gregorian
from .models import RecoveryAttempt, TaskEntity, UserEntity


class ApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    @staticmethod
    def recovery_data(**overrides):
        data = {
            "dateOfBirth": "1995-05-23",
            "securityQuestion": "first_school",
            "securityAnswer": "مدرسه شهید بهشتی تهران",
        }
        data.update(overrides)
        return data

    def register(self, username="userone", password="secret12", **overrides):
        data = {"username": username, "password": password, **self.recovery_data(**overrides)}
        return self.client.post("/api/auth/register/", data, format="json")

    @staticmethod
    def authorization(token):
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}

    def token_for(self, username="userone", password="secret12"):
        return self.register(username=username, password=password).data["result"]["token"]

    def create_task(self, token, title="کار اول", description=None):
        return self.client.post(
            "/api/tasks/",
            {"title": title, "description": description},
            format="json",
            **self.authorization(token),
        )

    def test_registration_hashes_password_and_recovery_answer(self):
        response = self.register()
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data["result"]["user"]["recoveryComplete"])
        user = UserEntity.objects.get(username="userone")
        self.assertTrue(check_password("secret12", user.password))
        self.assertTrue(check_password("مدرسه شهید بهشتی تهران", user.security_answer))
        self.assertEqual(user.date_of_birth, date(1995, 5, 23))
        self.assertNotIn("securityAnswer", response.data["result"])

    def test_registration_rejects_invalid_or_missing_recovery_information(self):
        cases = [
            ({"dateOfBirth": ""}, "تاریخ تولد"),
            ({"dateOfBirth": "not-a-date"}, "تاریخ تولد"),
            ({"dateOfBirth": (timezone.localdate() + timedelta(days=1)).isoformat()}, "آینده"),
            ({"securityQuestion": "made-up"}, "پرسش امنیتی"),
            ({"securityAnswer": "دو کلمه"}, "سه واژه"),
        ]
        for index, (values, expected) in enumerate(cases):
            with self.subTest(values=values):
                response = self.register(username=f"user{index}", **values)
                self.assertEqual(response.status_code, 400)
                self.assertIn(expected, response.data["message"])
        self.assertEqual(self.register().status_code, 201)
        self.assertEqual(self.register().status_code, 400)

    def test_jalali_gregorian_conversion_handles_boundaries_and_leap_year(self):
        self.assertEqual(jalali_to_gregorian(1403, 1, 1), date(2024, 3, 20))
        self.assertEqual(jalali_to_gregorian(1399, 12, 30), date(2021, 3, 20))
        self.assertEqual(gregorian_to_jalali(date(2024, 3, 20)), (1403, 1, 1))
        self.assertEqual(gregorian_to_jalali(date(2021, 3, 20)), (1399, 12, 30))
        with self.assertRaises(ValueError):
            jalali_to_gregorian(1402, 12, 30)

    def test_legacy_user_must_complete_recovery_info_before_protected_access(self):
        user = UserEntity.objects.create(username="legacy", password=make_password("secret12"))
        login = self.client.post("/api/auth/login/", {"username": "legacy", "password": "secret12"}, format="json")
        token = login.data["result"]["token"]
        self.assertFalse(login.data["result"]["user"]["recoveryComplete"])
        self.assertEqual(self.client.get("/api/tasks/", **self.authorization(token)).status_code, 403)
        self.assertEqual(self.client.get("/api/auth/recovery-info/", **self.authorization(token)).status_code, 200)
        complete = self.client.put(
            "/api/auth/recovery-info/", self.recovery_data(), format="json", **self.authorization(token)
        )
        self.assertEqual(complete.status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.has_recovery_information)
        self.assertEqual(self.create_task(token).status_code, 201)

    def test_password_recovery_requires_both_factors_and_keeps_errors_generic(self):
        self.register()
        cases = [
            {"username": "missing", **self.recovery_data()},
            {"username": "userone", **self.recovery_data(dateOfBirth="1995-05-24")},
            {"username": "userone", **self.recovery_data(securityAnswer="پاسخ کاملاً نادرست است")},
            {"username": "userone", "dateOfBirth": "not-a-date", "securityAnswer": "مدرسه شهید بهشتی تهران"},
        ]
        for values in cases:
            with self.subTest(values=values):
                response = self.client.post("/api/auth/recover/verify/", values, format="json")
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.data["message"], "بازیابی گذرواژه انجام نشد.")
        missing_username = self.client.post("/api/auth/recover/verify/", self.recovery_data(), format="json")
        self.assertEqual(missing_username.status_code, 400)
        self.assertIn("username", missing_username.data["message"])

    def test_password_recovery_resets_password_and_invalidates_access_tokens(self):
        access_token = self.token_for()
        verification = self.client.post(
            "/api/auth/recover/verify/", {"username": "userone", **self.recovery_data()}, format="json"
        )
        self.assertEqual(verification.status_code, 200)
        reset = self.client.post(
            "/api/auth/recover/reset/",
            {
                "recoveryToken": verification.data["result"]["recoveryToken"],
                "newPassword": "changed12",
                "newPasswordConfirmation": "changed12",
            },
            format="json",
        )
        self.assertEqual(reset.status_code, 200)
        self.assertEqual(self.client.get("/api/tasks/", **self.authorization(access_token)).status_code, 401)
        self.assertEqual(
            self.client.post("/api/auth/login/", {"username": "userone", "password": "changed12"}, format="json").status_code,
            200,
        )
        replay = self.client.post(
            "/api/auth/recover/reset/",
            {
                "recoveryToken": verification.data["result"]["recoveryToken"],
                "newPassword": "another12",
                "newPasswordConfirmation": "another12",
            },
            format="json",
        )
        self.assertEqual(replay.status_code, 400)

    def test_password_recovery_throttle_records_repeated_failures(self):
        self.register()
        payload = {"username": "userone", **self.recovery_data(securityAnswer="پاسخ کاملاً نادرست است")}
        for _ in range(5):
            response = self.client.post("/api/auth/recover/verify/", payload, format="json")
            self.assertEqual(response.data["message"], "بازیابی گذرواژه انجام نشد.")
        self.assertEqual(RecoveryAttempt.objects.get().failed_attempts, 5)
        self.assertIsNotNone(RecoveryAttempt.objects.get().locked_until)

    def test_task_creation_enforces_per_user_title_uniqueness_and_default_status(self):
        token = self.token_for()
        created = self.create_task(token, "کار یکتا")
        self.assertEqual(created.status_code, 201)
        self.assertFalse(created.data["result"]["status"])
        self.assertEqual(self.create_task(token, "کار یکتا").status_code, 400)
        second_token = self.token_for(username="usertwo")
        self.assertEqual(self.create_task(second_token, "کار یکتا").status_code, 201)
        with self.assertRaises(IntegrityError):
            TaskEntity.objects.create(user=UserEntity.objects.get(username="userone"), title="کار یکتا")

    def test_task_update_status_and_ownership_are_enforced(self):
        token = self.token_for()
        created = self.create_task(token, "کار اول", "شرح قدیمی").data["result"]
        updated = self.client.patch(
            f"/api/tasks/{created['taskId']}/",
            {"title": "کار به‌روز", "description": "شرح جدید"},
            format="json",
            **self.authorization(token),
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data["result"]["title"], "کار به‌روز")
        self.assertEqual(
            self.client.patch(
                f"/api/tasks/{created['taskId']}/status/", {"status": True}, format="json", **self.authorization(token)
            ).data["result"]["status"],
            True,
        )
        other_token = self.token_for(username="usertwo")
        denied = self.client.patch(
            f"/api/tasks/{created['taskId']}/", {"title": "سرقت"}, format="json", **self.authorization(other_token)
        )
        # Foreign and nonexistent task IDs intentionally share the same 404 response.
        self.assertEqual(denied.status_code, 404)
        self.assertEqual(self.client.patch("/api/tasks/99999/", {"title": "x"}, format="json", **self.authorization(token)).status_code, 404)

    def test_task_update_allows_own_title_but_rejects_another_duplicate(self):
        token = self.token_for()
        first = self.create_task(token, "یک").data["result"]
        second = self.create_task(token, "دو").data["result"]
        own_title = self.client.patch(
            f"/api/tasks/{first['taskId']}/", {"title": "یک"}, format="json", **self.authorization(token)
        )
        self.assertEqual(own_title.status_code, 200)
        duplicate = self.client.patch(
            f"/api/tasks/{second['taskId']}/", {"title": "یک"}, format="json", **self.authorization(token)
        )
        self.assertEqual(duplicate.status_code, 400)

    def test_title_search_is_scoped_to_owner(self):
        token = self.token_for()
        first = self.create_task(token, "گزارش قدیمی").data["result"]
        second = self.create_task(token, "یادداشت امروز").data["result"]
        other_token = self.token_for(username="usertwo")
        self.create_task(other_token, "گزارش خصوصی")
        search_result = self.client.get("/api/tasks/?search=گزارش", **self.authorization(token))
        self.assertEqual([item["taskId"] for item in search_result.data["result"]], [first["taskId"]])
        self.assertNotIn(second["taskId"], [item["taskId"] for item in search_result.data["result"]])
        self.assertEqual(self.client.get("/api/tasks/?search=خصوصی", **self.authorization(token)).data["result"], [])

    def test_deletion_requires_confirmation_and_removes_database_row(self):
        token = self.token_for()
        task = self.create_task(token).data["result"]
        self.assertEqual(self.client.delete(f"/api/tasks/{task['taskId']}/", format="json", **self.authorization(token)).status_code, 400)
        self.assertTrue(TaskEntity.objects.filter(task_id=task["taskId"]).exists())
        deleted = self.client.delete(
            f"/api/tasks/{task['taskId']}/", {"confirm": True}, format="json", **self.authorization(token)
        )
        self.assertEqual(deleted.status_code, 200)
        self.assertFalse(TaskEntity.objects.filter(task_id=task["taskId"]).exists())

    def test_change_password_validates_and_revokes_existing_token(self):
        token = self.token_for()
        endpoint = "/api/auth/change-password/"
        invalid = self.client.post(
            endpoint,
            {"currentPassword": "secret12", "newPassword": "short", "newPasswordConfirmation": "short"},
            format="json",
            **self.authorization(token),
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertTrue(check_password("secret12", UserEntity.objects.get(username="userone").password))
        changed = self.client.post(
            endpoint,
            {"currentPassword": "secret12", "newPassword": "newsecret12", "newPasswordConfirmation": "newsecret12"},
            format="json",
            **self.authorization(token),
        )
        self.assertEqual(changed.status_code, 200)
        self.assertEqual(self.client.get("/api/tasks/", **self.authorization(token)).status_code, 401)
        self.assertEqual(
            self.client.post("/api/auth/login/", {"username": "userone", "password": "newsecret12"}, format="json").status_code,
            200,
        )


    def test_task_title_boundary_values(self):
        token = self.token_for()
        response = self.create_task(token, "ا" * 255)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.create_task(token, "ب" * 256).status_code, 400)

    def test_task_rejects_blank_title_and_overlong_description(self):
        token = self.token_for()
        blank = self.create_task(token, "   ")
        self.assertEqual(blank.status_code, 400)
        too_long = self.create_task(token, "شرح طولانی", "x" * 5001)
        self.assertEqual(too_long.status_code, 400)

    def test_task_status_rejects_non_boolean_values(self):
        token = self.token_for()
        task = self.create_task(token, "وضعیت معتبر").data["result"]
        for invalid_status in ("true", 1, None):
            with self.subTest(status=invalid_status):
                response = self.client.patch(
                    f"/api/tasks/{task['taskId']}/status/",
                    {"status": invalid_status}, format="json", **self.authorization(token)
                )
                self.assertEqual(response.status_code, 400)

    def test_task_data_persists_after_database_refresh(self):
        token = self.token_for()
        created = self.create_task(token, "ماندگاری", "اطلاعات پایدار").data["result"]
        stored = TaskEntity.objects.get(task_id=created["taskId"])
        stored.refresh_from_db()
        self.assertEqual(stored.title, "ماندگاری")
        self.assertEqual(stored.description, "اطلاعات پایدار")
