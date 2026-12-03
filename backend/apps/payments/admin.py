from django.contrib import admin

from .models import Payment, PayRun


@admin.register(PayRun)
class PayRunAdmin(admin.ModelAdmin):
    list_display = ["id", "organization", "period_start", "period_end", "status", "total"]
    list_filter = ["status", "organization"]

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ["id", "pay_run", "farmer", "amount", "status", "mpesa_receipt"]
    list_filter = ["status"]

    def has_change_permission(self, request, obj=None):
        return False
