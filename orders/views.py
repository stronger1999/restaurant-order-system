from django.db import transaction
from drf_spectacular.utils import extend_schema
from rest_framework import decorators, permissions, response, viewsets
from rest_framework.exceptions import ValidationError

from restaurant.models import MenuItem

from .models import Order, OrderItem
from .serializers import AddOrderItemSerializer, OrderSerializer
from .workflow import transition


class OrderViewSet(viewsets.ModelViewSet):
    http_method_names = ["get", "post", "patch", "put", "delete", "options", "head"]
    serializer_class = OrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Order.objects.none()
        qs = (
            Order.objects.prefetch_related("items__menu_item")
            .all()
            .order_by("-created_at")
        )
        if self.action in ("update", "partial_update", "destroy"):
            qs = qs.select_for_update()
        return (
            qs if self.request.user.is_staff else qs.filter(customer=self.request.user)
        )

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        return super().update(request, *args, **kwargs)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        return super().destroy(request, *args, **kwargs)

    def perform_update(self, serializer):
        if serializer.instance.status != "DRAFT":
            raise ValidationError("Only drafts can be edited.")
        serializer.save()

    def perform_destroy(self, instance):
        if instance.status != "DRAFT":
            raise ValidationError("Only drafts can be deleted.")
        instance.delete()

    def perform_create(self, serializer):
        serializer.save(customer=self.request.user)

    @extend_schema(request=AddOrderItemSerializer, responses=OrderSerializer)
    @decorators.action(detail=True, methods=["post"])
    @transaction.atomic
    def add_item(self, request, pk=None):
        order = Order.objects.select_for_update().get(pk=self.get_object().pk)
        if order.status != Order.Status.DRAFT:
            return response.Response(
                {"detail": "Items can only be added to draft orders."}, status=400
            )
        s = AddOrderItemSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        item = MenuItem.objects.get(id=s.validated_data["menu_item_id"])
        OrderItem.objects.create(
            order=order,
            menu_item=item,
            quantity=s.validated_data["quantity"],
            unit_price=item.price,
        )
        return response.Response(OrderSerializer(order).data)

    def _set_status(self, order, new_status):
        try:
            updated = transition(order.pk, new_status)
        except ValueError as e:
            raise ValidationError(str(e))
        return response.Response(OrderSerializer(updated).data)

    @extend_schema(request=None, responses=OrderSerializer)
    @decorators.action(
        detail=True, methods=["post"], permission_classes=[permissions.IsAdminUser]
    )
    def complete(self, request, pk=None):
        return self._set_status(self.get_object(), Order.Status.COMPLETED)

    @extend_schema(request=None, responses=OrderSerializer)
    @decorators.action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        return self._set_status(self.get_object(), Order.Status.SUBMITTED)

    @extend_schema(request=None, responses=OrderSerializer)
    @decorators.action(
        detail=True, methods=["post"], permission_classes=[permissions.IsAdminUser]
    )
    def mark_preparing(self, request, pk=None):
        return self._set_status(self.get_object(), Order.Status.PREPARING)

    @extend_schema(request=None, responses=OrderSerializer)
    @decorators.action(
        detail=True, methods=["post"], permission_classes=[permissions.IsAdminUser]
    )
    def mark_ready(self, request, pk=None):
        return self._set_status(self.get_object(), Order.Status.READY)

    @extend_schema(request=None, responses=OrderSerializer)
    @decorators.action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        return self._set_status(self.get_object(), Order.Status.CANCELLED)
