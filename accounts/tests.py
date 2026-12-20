from django.contrib.auth.models import User
from rest_framework.test import APITestCase


class AccountTests(APITestCase):
    def test_register_user_hashes_password(self):
        response = self.client.post(
            "/api/auth/register/",
            {
                "username": "customer",
                "email": "customer@example.com",
                "password": "OrangeRiver!482",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        user = User.objects.get(username="customer")
        self.assertTrue(user.check_password("OrangeRiver!482"))

    def test_no_unverified_login(self):
        self.assertEqual(self.client.post("/api/auth/social-login/").status_code, 404)
