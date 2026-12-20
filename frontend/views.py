from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

from django import forms
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.db.models.functions import TruncDate
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from orders.models import Order, OrderItem
from orders.workflow import NEXT, transition
from payments.models import Payment
from payments.services import decide, start
from restaurant.models import MenuItem, RestaurantTable


def available():
    return MenuItem.objects.select_related("category").filter(
        is_available=True, price__gt=0
    )


def home(request):
    return render(
        request, "frontend/home.html", {"items": available().order_by("pk")[:4]}
    )


def menu(request):
    query = request.GET.get("q", "").strip()[:100]
    category = request.GET.get("category", "")
    items = available()
    categories = (
        items.order_by("category__name")
        .values_list("category__name", flat=True)
        .distinct()
    )
    if query:
        items = items.filter(Q(name__icontains=query) | Q(description__icontains=query))
    if category:
        items = items.filter(category__name=category)
    return render(
        request,
        "frontend/menu.html",
        dict(
            items=items.order_by("pk"),
            categories=categories,
            query=query,
            selected=category,
        ),
    )


def product_details(request, item_id):
    item = get_object_or_404(available(), pk=item_id)
    related = available().filter(category=item.category).exclude(pk=item_id)[:3]
    return render(
        request, "frontend/product_details.html", dict(item=item, items=related)
    )


@require_POST
def update_cart(request, item_id, action):
    basket = request.session.get("cart", {})
    key = str(item_id)
    count = basket.get(key, 0)
    if action == "remove":
        count = 0
    elif action == "decrease":
        count -= 1
    else:
        item = get_object_or_404(available(), pk=item_id)
        try:
            amount = int(request.POST.get("quantity", 1))
        except ValueError:
            amount = 0
        if not 1 <= amount <= 50 - count:
            messages.error(request, "Choose between 1 and 50 portions per dish.")
            return redirect("cart")
        count += amount
        if action == "add":
            messages.success(request, f"{item.name} added to your cart.")
    if count > 0:
        basket[key] = count
    else:
        basket.pop(key, None)
    request.session["cart"] = basket
    request.session.pop("checkout", None)
    return redirect("cart")


def summary(request):
    basket = request.session.get("cart", {})
    lines = []
    valid = {}
    for item in available().filter(pk__in=basket.keys()).order_by("pk"):
        qty = basket[str(item.pk)]
        valid[str(item.pk)] = qty
        lines.append(dict(item=item, qty=qty, total=item.price * qty))
    if basket != valid:
        messages.warning(
            request, "An unavailable dish was removed. Please review your cart."
        )
        request.session["cart"] = valid
        request.session.pop("checkout", None)
    return dict(lines=lines, total=sum((l["total"] for l in lines), Decimal("0.00")))


def cart(request):
    return render(request, "frontend/cart.html", summary(request))


class CheckoutForm(forms.Form):
    table = forms.ModelChoiceField(
        RestaurantTable.objects.filter(is_active=True).order_by("number"),
        required=False,
        empty_label="Takeaway",
    )
    notes = forms.CharField(
        required=False,
        max_length=400,
        widget=forms.Textarea(
            attrs={"rows": 3, "placeholder": "For example, sauce on the side"}
        ),
    )
    payment_method = forms.ChoiceField(
        choices=[("OFFLINE", "Pay at the counter"), ("ONLINE", "BLIK simulator")],
        widget=forms.RadioSelect,
        initial="OFFLINE",
    )
    outcome = forms.ChoiceField(
        required=False,
        choices=[
            ("demo_success", "Simulate approval"),
            ("demo_fail", "Simulate decline"),
        ],
    )
    token = forms.UUIDField(widget=forms.HiddenInput)


def snapshot(lines):
    return [[l["item"].pk, l["qty"], str(l["item"].price)] for l in lines]


@transaction.atomic
def place(user, data, lines):
    current = MenuItem.objects.select_for_update().filter(
        pk__in=[l["item"].pk for l in lines], is_available=True
    )
    prices = dict(current.values_list("pk", "price"))
    if any(prices.get(l["item"].pk) != l["item"].price for l in lines):
        raise ValueError("The menu changed. Please check your cart.")
    order = Order.objects.create(
        customer=user,
        table=data["table"],
        notes=data["notes"],
        checkout_key=data["token"],
    )
    for line in lines:
        OrderItem.objects.create(
            order=order,
            menu_item=line["item"],
            quantity=line["qty"],
            unit_price=line["item"].price,
        )
    token = (
        (data["outcome"] or "demo_success")
        if data["payment_method"] == "ONLINE"
        else None
    )
    return start(order.pk, token, web=True)


@login_required
def checkout(request):
    ctx = summary(request)
    if not ctx["lines"]:
        return redirect("cart")
    state = request.session.get("checkout", {})
    if request.method == "POST":
        form = CheckoutForm(request.POST)
        if form.is_valid():
            data = form.cleaned_data
            if state.get("token") != str(data["token"]) or state.get(
                "lines"
            ) != snapshot(ctx["lines"]):
                messages.error(
                    request, "Your cart has changed. Check it before ordering again."
                )
                return redirect("cart")
            try:
                payment = place(request.user, data, ctx["lines"])
            except IntegrityError:
                if not Order.objects.filter(
                    customer=request.user, checkout_key=data["token"]
                ).exists():
                    raise
                return redirect("my_orders")
            except ValueError as exc:
                messages.error(request, str(exc))
                return redirect("cart")
            request.session.pop("checkout", None)
            if payment.status == "FAILED":
                messages.error(
                    request,
                    "Demo payment declined. Your cart is saved for another try.",
                )
            else:
                request.session["cart"] = {}
                messages.success(request, f"Order #{payment.order_id} received.")
            return redirect("my_orders")
    else:
        token = str(uuid4())
        request.session["checkout"] = dict(token=token, lines=snapshot(ctx["lines"]))
        form = CheckoutForm(initial={"token": token})
    return render(request, "frontend/checkout.html", dict(**ctx, form=form))


def cards(qs):
    stages = ["SUBMITTED", "PREPARING", "READY", "COMPLETED"]
    for order in qs.select_related("table", "customer").prefetch_related(
        "payments", "items__menu_item"
    ):
        payment = next(iter(order.payments.all()), None)
        index = stages.index(order.status) if order.status in stages else -1
        yield dict(
            order=order, payment=payment, index=index, next=NEXT.get(order.status)
        )


@login_required
def my_orders(request):
    qs = (
        Order.objects.filter(customer=request.user)
        .exclude(status="DRAFT")
        .order_by("-pk")
    )
    return render(
        request,
        "frontend/my_orders.html",
        dict(cards=list(cards(qs)), steps=["Received", "Preparing", "Ready", "Served"]),
    )


@staff_member_required(login_url="customer_login")
def kitchen(request):
    today = timezone.localdate()
    active = Order.objects.filter(status__in=NEXT).order_by("pk")
    start_date = today - timedelta(days=6)
    paid = Payment.objects.filter(status="APPROVED")
    sales = paid.filter(updated_at__date=today)
    days = (
        paid.filter(updated_at__date__range=(start_date, today))
        .annotate(day=TruncDate("updated_at"))
        .values("day")
        .annotate(amount=Sum("amount"))
    )
    amounts = {row["day"]: row["amount"] for row in days}
    peak = max(amounts.values(), default=1) or 1
    week = []
    for i in range(7):
        day = start_date + timedelta(days=i)
        value = amounts.get(day, 0)
        week.append(dict(day=day, value=value, height=round(84 * value / peak)))
    revenue = sales.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    top = (
        OrderItem.objects.filter(order_id__in=sales.values("order_id"))
        .values("menu_item__name")
        .annotate(units=Sum("quantity"))
        .order_by("-units")[:5]
    )
    return render(
        request,
        "frontend/kitchen.html",
        dict(
            week=week,
            cards=list(cards(active)),
            top=top,
            revenue=revenue,
            today=today,
            sold=sales.count(),
            pending=Payment.objects.filter(status="PENDING", method="OFFLINE").count(),
        ),
    )


@staff_member_required(login_url="customer_login")
@require_POST
def manage_order(request, pk):
    order = get_object_or_404(Order, pk=pk)
    action = request.POST.get("action")
    try:
        if action in ("approve", "reject"):
            payment = get_object_or_404(order.payments, pk=request.POST.get("payment"))
            decide(payment.pk, request.user, action == "approve")
        elif action in NEXT.values():
            transition(pk, action)
        else:
            raise ValueError("Unknown action.")
        messages.success(request, f"Order #{pk} updated.")
    except ValueError as exc:
        messages.error(request, str(exc))
    return redirect("kitchen")


def customer_register(request):
    if request.user.is_authenticated:
        return redirect("menu")
    form = UserCreationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        login(request, form.save(), backend="django.contrib.auth.backends.ModelBackend")
        return redirect("checkout" if request.session.get("cart") else "menu")
    return render(request, "frontend/register.html", dict(form=form))
