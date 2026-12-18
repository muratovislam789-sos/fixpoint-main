from django.contrib import admin

from .models import RepairRequest, StatusHistory


class StatusHistoryInline(admin.TabularInline):
    model = StatusHistory
    extra = 0
    can_delete = False
    readonly_fields = ("previous_status", "new_status", "comment", "changed_by", "created_at")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(RepairRequest)
class RepairRequestAdmin(admin.ModelAdmin):
    list_display = ("ticket_number", "device_model", "category", "customer", "status", "estimated_cost", "created_at")
    list_filter = ("status", "category", "created_at")
    search_fields = ("ticket_number", "device_model", "issue_description", "customer__username", "customer__email")
    readonly_fields = ("ticket_number", "created_at", "updated_at")
    list_select_related = ("customer",)
    inlines = (StatusHistoryInline,)

    def has_add_permission(self, request):
        return False

    def save_model(self, request, obj, form, change):
        obj._changed_by = request.user
        obj._history_comment = obj.master_comment or "Мастер обновил заявку"
        super().save_model(request, obj, form, change)


@admin.register(StatusHistory)
class StatusHistoryAdmin(admin.ModelAdmin):
    list_display = ("repair_request", "previous_status", "new_status", "changed_by", "created_at")
    list_filter = ("new_status", "created_at")
    search_fields = ("repair_request__ticket_number", "repair_request__device_model", "comment")
    readonly_fields = ("repair_request", "previous_status", "new_status", "comment", "changed_by", "created_at")
    list_select_related = ("repair_request", "changed_by")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

