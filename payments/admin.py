from django.contrib import admin

from .models import Payment
from .services import decide


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "order",
        "method",
        "status",
        "amount",
        "approved_by",
        "created_at",
    )
    list_filter = ("method", "status", "created_at")
    search_fields = ("transaction_reference", "order__customer__username")
    readonly_fields = [f.name for f in Payment._meta.fields]
    actions = ["approve_offline_payments", "reject_offline_payments"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def review(self, request, qs, approved):
        count = 0
        for pk in qs.values_list("pk", flat=True):
            try:
                decide(pk, request.user, approved)
            except ValueError:
                continue
            count += 1
        self.message_user(request, f"{count} pending payment(s) updated.")

    @admin.action(description="Approve selected counter payments")
    def approve_offline_payments(self, request, queryset):
        self.review(request, queryset, True)

    @admin.action(description="Reject selected counter payments")
    def reject_offline_payments(self, request, queryset):
        self.review(request, queryset, False)
