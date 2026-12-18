import uuid

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.urls import reverse


def make_ticket_number():
    return "FP-" + uuid.uuid4().hex[:8].upper()


class RepairRequest(models.Model):
    class Category(models.TextChoices):
        PHONE = "phone", "Телефон"
        LAPTOP = "laptop", "Ноутбук"
        DESKTOP = "desktop", "Компьютер"
        TABLET = "tablet", "Планшет"
        TV = "tv", "Телевизор"
        CONSOLE = "console", "Игровая приставка"
        OTHER = "other", "Другое"

    class Status(models.TextChoices):
        NEW = "new", "Новая"
        WAITING_CONFIRMATION = "waiting_confirmation", "Ожидает подтверждения"
        ACCEPTED = "accepted", "Принята в работу"
        DIAGNOSTICS = "diagnostics", "Диагностика"
        WAITING_PARTS = "waiting_parts", "Ожидает запчасти"
        REPAIRING = "repairing", "Ремонтируется"
        READY = "ready", "Готова к выдаче"
        COMPLETED = "completed", "Завершена"
        CANCELLED = "cancelled", "Отменена"

    ticket_number = models.CharField(max_length=16, unique=True, default=make_ticket_number, editable=False)
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="repair_requests")
    category = models.CharField(max_length=16, choices=Category.choices)
    device_model = models.CharField(max_length=120)
    serial_number = models.CharField(max_length=80, blank=True)
    issue_description = models.TextField()
    status = models.CharField(max_length=32, choices=Status.choices, default=Status.NEW, db_index=True)
    estimated_cost = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)])
    master_comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "заявка"
        verbose_name_plural = "заявки"
        indexes = [
            models.Index(fields=("status", "created_at"), name="basic_status_created_idx"),
            models.Index(fields=("category", "created_at"), name="basic_category_created_idx"),
        ]

    def save(self, *args, **kwargs):
        is_new = self._state.adding
        previous_status = None
        if not is_new:
            previous_status = type(self).objects.filter(pk=self.pk).values_list("status", flat=True).first()
        with transaction.atomic():
            super().save(*args, **kwargs)
            if is_new or previous_status != self.status:
                StatusHistory.objects.create(
                    repair_request=self,
                    previous_status=previous_status or "",
                    new_status=self.status,
                    comment=getattr(self, "_history_comment", "Заявка создана" if is_new else "Статус обновлён"),
                    changed_by=getattr(self, "_changed_by", None),
                )

    def __str__(self):
        return f"{self.ticket_number} — {self.device_model}"

    def get_absolute_url(self):
        return reverse("request_detail", kwargs={"pk": self.pk})

    @property
    def can_customer_edit(self):
        return self.status in (self.Status.NEW, self.Status.WAITING_CONFIRMATION)

    @property
    def status_index(self):
        steps = [self.Status.NEW, self.Status.WAITING_CONFIRMATION, self.Status.ACCEPTED, self.Status.DIAGNOSTICS, self.Status.WAITING_PARTS, self.Status.REPAIRING, self.Status.READY, self.Status.COMPLETED]
        return steps.index(self.status) if self.status in steps else -1


class StatusHistory(models.Model):
    repair_request = models.ForeignKey(RepairRequest, on_delete=models.CASCADE, related_name="history")
    previous_status = models.CharField(max_length=32, choices=RepairRequest.Status.choices, blank=True)
    new_status = models.CharField(max_length=32, choices=RepairRequest.Status.choices)
    comment = models.CharField(max_length=240, blank=True)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="repair_status_changes")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ("created_at", "pk")
        verbose_name = "изменение статуса"
        verbose_name_plural = "история статусов"

    def __str__(self):
        return f"{self.repair_request.ticket_number}: {self.get_new_status_display()}"

