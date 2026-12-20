from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from orders.models import Order, OrderItem
from orders.workflow import transition
from payments.models import Payment
from payments.services import decide, start
from restaurant.models import MenuItem, RestaurantTable


class RestaurantFlow(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())
        cls.item = MenuItem.objects.get(name="Chicken Burger")
        cls.user = User.objects.create_user(username="guest")
        cls.staff = User.objects.create_user(username="staff", is_staff=True)
        cls.other = User.objects.create_user(username="other")

    def setUp(self):
        self.client.force_login(self.user)
        self.api = APIClient()
        self.api.force_authenticate(self.user)

    def add(self, quantity=2):
        return self.client.post(f"/cart/add/{self.item.id}/", {"quantity": quantity})

    def form(self):
        self.add()
        page = self.client.get("/checkout/")
        return dict(
            token=page.context["form"].initial["token"], payment_method="OFFLINE"
        )

    def checkout(self, **changes):
        data = self.form()
        data.update(changes)
        self.assertRedirects(self.client.post("/checkout/", data), "/orders/")
        return Payment.objects.latest("id")

    def test_seed_repeat(self):
        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(MenuItem.objects.count(), 12)
        self.assertFalse(User.objects.filter(is_superuser=True).exists())
        self.assertEqual(RestaurantTable.objects.count(), 8)

    def test_details(self):
        for dish in MenuItem.objects.all():
            self.assertContains(self.client.get(f"/menu/item/{dish.id}/"), dish.name)
        self.assertContains(self.client.get("/menu/?q=pasta"), "Pasta Alfredo")
        self.assertNotContains(
            self.client.get("/menu/?category=Drinks"), "Chicken Burger"
        )

    def test_quantity_controls(self):
        self.add()
        for action, count in [("increase", 3), ("decrease", 2), ("remove", 0)]:
            self.client.post(f"/cart/{action}/{self.item.pk}/")
            self.assertEqual(sum(self.client.session["cart"].values()), count)
        self.add(-2)
        self.assertFalse(self.client.session["cart"])
        self.assertEqual(self.client.get(f"/cart/add/{self.item.pk}/").status_code, 405)

    def test_unavailable(self):
        data = self.form()
        MenuItem.objects.filter(pk=self.item.pk).update(is_available=False)
        self.client.post("/checkout/", data)
        self.assertFalse(Order.objects.exists())
        self.assertFalse(self.client.session["cart"])

    def test_reprice(self):
        data = self.form()
        MenuItem.objects.filter(pk=self.item.pk).update(price="42.00")
        self.assertRedirects(self.client.post("/checkout/", data), "/cart/")
        self.assertFalse(Payment.objects.exists())

    def test_replay(self):
        data = self.form()
        self.client.post("/checkout/", data)
        self.add()
        self.client.post("/checkout/", data)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(str(Payment.objects.get().amount), "59.98")

    def test_inactive_table(self):
        data = self.form()
        table = RestaurantTable.objects.first()
        table.is_active = False
        table.save()
        response = self.client.post("/checkout/", dict(**data, table=table.pk))
        self.assertIn("table", response.context["form"].errors)
        self.assertFalse(Order.objects.exists())

    def test_declined_cart_is_preserved(self):
        p = self.checkout(payment_method="ONLINE", outcome="demo_fail")
        self.assertEqual(p.order.status, "REJECTED")
        self.assertTrue(self.client.session["cart"])
        self.assertEqual(p.status, "FAILED")

    def test_approval_and_kitchen(self):
        p = self.checkout()
        self.assertFalse(self.client.session["cart"])
        self.assertEqual(self.client.get("/kitchen/").status_code, 302)
        endpoint = f"/kitchen/{p.order_id}/"
        self.client.post(endpoint, {"action": "approve", "payment": p.pk})
        self.assertEqual(Payment.objects.get().status, "PENDING")
        self.client.force_login(self.staff)
        self.client.post(endpoint, {"action": "approve", "payment": p.pk})
        self.assertEqual(Payment.objects.get().status, "APPROVED")
        self.assertContains(self.client.get("/kitchen/"), "59.98 PLN")
        for action in ["PREPARING", "READY", "COMPLETED"]:
            self.client.post(endpoint, {"action": action})
            self.assertEqual(Order.objects.get().status, action)
        self.assertNotContains(self.client.get("/kitchen/"), "Mark served")

    def test_reject_cannot_be_approved_again(self):
        p = self.checkout()
        decide(p.pk, self.staff, False)
        self.assertEqual(Order.objects.get().status, "REJECTED")
        with self.assertRaises(ValueError):
            decide(p.pk, self.staff, True)

    def test_invalid_steps(self):
        p = self.checkout()
        with self.assertRaises(ValueError):
            transition(p.order_id, "PREPARING")
        decide(p.pk, self.staff, True)
        with self.assertRaises(ValueError):
            transition(p.order_id, "READY")
        with self.assertRaises(ValueError):
            start(p.order_id)

    def test_order_is_private(self):
        p = self.checkout(notes="Blue napkin")
        self.client.force_login(self.other)
        self.api.force_authenticate(self.other)
        self.assertNotContains(self.client.get("/orders/"), "Blue napkin")
        self.assertEqual(self.api.get(f"/api/orders/{p.order_id}/").status_code, 404)
        self.assertEqual(self.api.get(f"/api/payments/{p.id}/").status_code, 404)

    def test_immutable_receipt(self):
        p = self.checkout(payment_method="ONLINE", outcome="demo_success")
        url = f"/api/orders/{p.order_id}/"
        self.assertEqual(self.api.patch(url, {"notes": "rewrite"}).status_code, 400)
        self.assertEqual(self.api.delete(url).status_code, 400)
        self.assertEqual(self.api.post(url + "cancel/").status_code, 400)

    def test_api_approved(self):
        order = Order.objects.create(customer=self.user)
        OrderItem.objects.create(
            order=order, menu_item=self.item, quantity=1, unit_price=self.item.price
        )
        r = self.api.post(
            "/api/payments/online/",
            dict(order_id=order.pk, sandbox_token="tok_success"),
        )
        self.assertEqual(r.data["status"], "APPROVED")
        self.assertEqual(
            self.api.post(
                "/api/payments/offline/", dict(order_id=order.pk)
            ).status_code,
            400,
        )

    @override_settings(STRIPE_DEMO_MODE=False, STRIPE_SECRET_KEY="sk_test_fixture")
    @patch("stripe.PaymentIntent.create")
    def test_stripe_test_response(self, create):
        create.return_value.status = "succeeded"
        create.return_value.id = "pi_mock"
        order = Order.objects.create(customer=self.user)
        OrderItem.objects.create(
            order=order, menu_item=self.item, quantity=1, unit_price=self.item.price
        )
        p = start(order.pk, "pm_card_visa")
        self.assertEqual(p.status, "APPROVED")
        self.assertEqual(create.call_args.kwargs["amount"], 2999)
