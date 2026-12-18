from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from repairs.models import RepairRequest, StatusHistory

User = get_user_model()

USERS = [
    {"username": "client_anna", "password": "ClientDemo2026!", "first_name": "Анна", "email": "anna@example.test"},
    {"username": "client_timur", "password": "ClientDemo2026!", "first_name": "Тимур", "email": "timur@example.test"},
    {"username": "admin", "password": "RepairAdmin2026!", "first_name": "Мастер", "email": "admin@example.test", "is_staff": True, "is_superuser": True},
]

EXAMPLE_REQUESTS = [
    ("client_anna", "EXAMPLE-01", "phone", "iPhone 14", "После падения треснул экран, сенсор работает не во всех местах.", "new", "", 1),
    ("client_timur", "EXAMPLE-02", "laptop", "Lenovo IdeaPad 5", "Ноутбук перегревается и выключается во время работы.", "waiting_confirmation", "18000.00", 2),
    ("client_anna", "EXAMPLE-03", "desktop", "Домашний компьютер", "Компьютер включается, но изображение на мониторе не появляется.", "accepted", "12000.00", 3),
    ("client_timur", "EXAMPLE-04", "tablet", "iPad 10", "Планшет перестал заряжаться после попадания влаги.", "diagnostics", "9000.00", 4),
    ("client_anna", "EXAMPLE-05", "tv", "Samsung TV 50", "На экране периодически появляются цветные полосы.", "waiting_parts", "35000.00", 5),
    ("client_timur", "EXAMPLE-06", "console", "PlayStation 5", "Приставка сильно шумит и показывает предупреждение о перегреве.", "repairing", "22000.00", 6),
    ("client_anna", "EXAMPLE-07", "phone", "Samsung Galaxy A54", "Разъём зарядки шатается, питание часто отключается.", "ready", "15000.00", 7),
    ("client_timur", "EXAMPLE-08", "laptop", "ASUS VivoBook", "После включения появляется синий экран и система не запускается.", "completed", "11000.00", 8),
    ("client_anna", "EXAMPLE-09", "desktop", "Офисный компьютер", "Компьютер работает медленно и долго открывает программы.", "cancelled", "", 9),
    ("client_timur", "EXAMPLE-10", "other", "Робот-пылесос", "Робот перестал возвращаться на зарядную станцию.", "new", "", 10),
]

STATUS_PATH = [RepairRequest.Status.NEW, RepairRequest.Status.WAITING_CONFIRMATION, RepairRequest.Status.ACCEPTED,
               RepairRequest.Status.DIAGNOSTICS, RepairRequest.Status.WAITING_PARTS, RepairRequest.Status.REPAIRING,
               RepairRequest.Status.READY, RepairRequest.Status.COMPLETED]


class Command(BaseCommand):
    help = "Создаёт демонстрационные аккаунты. Для примеров заявок добавьте --with-requests."

    def add_arguments(self, parser):
        parser.add_argument("--with-requests", action="store_true", help="Добавить десять учебных заявок для показа фильтров и статистики.")

    def handle(self, *args, **options):
        users = {}
        for data in USERS:
            values = {key: value for key, value in data.items() if key not in {"username", "password"}}
            user, _ = User.objects.get_or_create(username=data["username"], defaults=values)
            for field, value in values.items():
                setattr(user, field, value)
            user.set_password(data["password"])
            user.save()
            users[user.username] = user

        if options["with_requests"]:
            self.create_example_requests(users)
        total = RepairRequest.objects.count()
        self.stdout.write(self.style.SUCCESS(f"Аккаунты готовы. Заявок в базе: {total}."))
        self.stdout.write("Клиенты: client_anna / ClientDemo2026! и client_timur / ClientDemo2026!")
        self.stdout.write("Администратор: admin / RepairAdmin2026!")

    def create_example_requests(self, users):
        now = timezone.now()
        for username, marker, category, model, issue, final_status, cost, days_ago in EXAMPLE_REQUESTS:
            customer = users[username]
            repair, created = RepairRequest.objects.get_or_create(
                customer=customer,
                serial_number=marker,
                defaults={"category": category, "device_model": model, "issue_description": issue, "status": RepairRequest.Status.NEW},
            )
            repair.category = category
            repair.device_model = model
            repair.issue_description = issue
            repair.status = RepairRequest.Status.NEW
            repair.estimated_cost = cost or None
            repair._changed_by = customer
            repair.save()
            repair.history.all().delete()
            created_at = now - timedelta(days=days_ago)
            RepairRequest.objects.filter(pk=repair.pk).update(created_at=created_at, updated_at=created_at)
            repair.status = RepairRequest.Status.NEW
            initial_event = StatusHistory.objects.create(repair_request=repair, previous_status="", new_status=repair.status, comment="Демонстрационная заявка клиента", changed_by=customer)
            StatusHistory.objects.filter(pk=initial_event.pk).update(created_at=created_at)
            path = [RepairRequest.Status.CANCELLED] if final_status == RepairRequest.Status.CANCELLED else STATUS_PATH[1:STATUS_PATH.index(final_status) + 1]
            for index, status in enumerate(path, start=1):
                repair.status = status
                repair._changed_by = users["admin"]
                repair._history_comment = "Пример изменения статуса"
                repair.save(update_fields=["status", "updated_at"])
                event = repair.history.order_by("-created_at").first()
                StatusHistory.objects.filter(pk=event.pk).update(created_at=min(created_at + timedelta(hours=index * 4), now))
        self.stdout.write("Добавлены демонстрационные заявки (не реальные обращения клиентов).")

