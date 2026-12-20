from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import decorators, permissions, response, viewsets

from orders.models import Order

from .models import Payment
from .serializers import (
    OfflinePaymentSerializer,
    OnlinePaymentSerializer,
    PaymentSerializer,
)
from .services import decide, start


class PaymentViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = PaymentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Payment.objects.none()
        qs = Payment.objects.select_related("order", "approved_by").order_by(
            "-created_at"
        )
        return (
            qs
            if self.request.user.is_staff
            else qs.filter(order__customer=self.request.user)
        )

    def perform(self, fn, *args):
        try:
            return response.Response(PaymentSerializer(fn(*args)).data)
        except ValueError as e:
            return response.Response({"detail": str(e)}, status=400)

    def pay(self, request, serializer):
        data = serializer(data=request.data)
        data.is_valid(raise_exception=True)
        qs = Order.objects.all()
        if not request.user.is_staff:
            qs = qs.filter(customer=request.user)
        order = get_object_or_404(qs, pk=data.validated_data["order_id"])
        return self.perform(start, order.pk, data.validated_data.get("sandbox_token"))

    @extend_schema(request=OnlinePaymentSerializer, responses=PaymentSerializer)
    @decorators.action(detail=False, methods=["post"])
    def online(self, request):
        return self.pay(request, OnlinePaymentSerializer)

    @extend_schema(request=OfflinePaymentSerializer, responses=PaymentSerializer)
    @decorators.action(detail=False, methods=["post"])
    def offline(self, request):
        return self.pay(request, OfflinePaymentSerializer)

    @extend_schema(request=None, responses=PaymentSerializer)
    @decorators.action(
        detail=True, methods=["post"], permission_classes=[permissions.IsAdminUser]
    )
    def approve_offline(self, request, pk=None):
        return self.perform(decide, self.get_object().pk, request.user, True)

    @extend_schema(request=None, responses=PaymentSerializer)
    @decorators.action(
        detail=True, methods=["post"], permission_classes=[permissions.IsAdminUser]
    )
    def reject_offline(self, request, pk=None):
        return self.perform(decide, self.get_object().pk, request.user, False)
