from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Avg, Count, F, Max, Min, Q, Sum
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.generic import DetailView, ListView

from .forms import RegistrationForm, RepairRequestForm, StaffRepairForm
from .models import RepairRequest


def home(request):
    return render(request, "home.html")


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Регистрация завершена. Теперь можно создать заявку.")
        return redirect("dashboard")
    return render(request, "registration/register.html", {"form": form})


@login_required
def dashboard(request):
    if request.user.is_staff:
        return redirect("staff_dashboard")
    own = RepairRequest.objects.filter(customer=request.user)
    totals = own.aggregate(
        total=Count("id"),
        active=Count("id", filter=~Q(status__in=[RepairRequest.Status.COMPLETED, RepairRequest.Status.CANCELLED])),
        completed=Count("id", filter=Q(status=RepairRequest.Status.COMPLETED)),
    )
    return render(request, "account/dashboard.html", {"totals": totals, "recent_requests": own[:5]})


class RequestFilterMixin:
    paginate_by = 10
    context_object_name = "requests"

    def filtered_queryset(self, queryset):
        query = self.request.GET.get("q", "").strip()
        status = self.request.GET.get("status", "")
        category = self.request.GET.get("category", "")
        sort = self.request.GET.get("sort", "newest")
        if query:
            condition = Q(ticket_number__icontains=query) | Q(device_model__icontains=query) | Q(issue_description__icontains=query)
            if getattr(self, "staff_mode", False):
                condition |= Q(customer__username__icontains=query) | Q(customer__first_name__icontains=query)
            queryset = queryset.filter(condition)
        if status in RepairRequest.Status.values:
            queryset = queryset.filter(status=status)
        if category in RepairRequest.Category.values:
            queryset = queryset.filter(category=category)
        order_by = {
            "newest": "-created_at",
            "oldest": "created_at",
            "cost_low": F("estimated_cost").asc(nulls_last=True),
            "cost_high": F("estimated_cost").desc(nulls_last=True),
        }
        return queryset.order_by(order_by.get(sort, "-created_at"), "-pk")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            "query": self.request.GET.get("q", "").strip(),
            "selected_status": self.request.GET.get("status", ""),
            "selected_category": self.request.GET.get("category", ""),
            "selected_sort": self.request.GET.get("sort", "newest"),
            "status_choices": RepairRequest.Status.choices,
            "category_choices": RepairRequest.Category.choices,
        })
        return context


class CustomerRequestListView(RequestFilterMixin, ListView):
    template_name = "repairs/request_list.html"
    staff_mode = False

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(f"{reverse('login')}?next={request.path}")
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        return self.filtered_queryset(RepairRequest.objects.filter(customer=self.request.user))


class StaffRequestListView(RequestFilterMixin, ListView):
    template_name = "repairs/staff_list.html"
    staff_mode = True

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(f"{reverse('login')}?next={request.path}")
        if not request.user.is_staff:
            return HttpResponseForbidden("Доступ только для мастеров.")
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        return self.filtered_queryset(RepairRequest.objects.select_related("customer"))


class RequestDetailView(DetailView):
    model = RepairRequest
    template_name = "repairs/request_detail.html"
    context_object_name = "repair"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(f"{reverse('login')}?next={request.path}")
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        queryset = RepairRequest.objects.select_related("customer").prefetch_related("history__changed_by")
        if self.request.user.is_staff:
            return queryset
        return queryset.filter(customer=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["status_choices"] = RepairRequest.Status.choices
        return context


@login_required
def request_create(request):
    if request.user.is_staff:
        messages.info(request, "Заявки создают клиенты. В панели мастера можно управлять поступившими обращениями.")
        return redirect("staff_dashboard")
    form = RepairRequestForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        repair = form.save(commit=False)
        repair.customer = request.user
        repair._changed_by = request.user
        repair._history_comment = "Клиент отправил заявку"
        repair.save()
        messages.success(request, f"Заявка {repair.ticket_number} создана.")
        return redirect("request_detail", pk=repair.pk)
    return render(request, "repairs/request_form.html", {"form": form, "heading": "Новая заявка", "button_text": "Отправить заявку"})


@login_required
def request_edit(request, pk):
    repair = get_object_or_404(RepairRequest, pk=pk, customer=request.user)
    if not repair.can_customer_edit:
        messages.error(request, "Заявку уже приняли в работу, редактирование закрыто.")
        return redirect("request_detail", pk=repair.pk)
    form = RepairRequestForm(request.POST or None, instance=repair)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Изменения сохранены.")
        return redirect("request_detail", pk=repair.pk)
    return render(request, "repairs/request_form.html", {"form": form, "repair": repair, "heading": "Изменить заявку", "button_text": "Сохранить"})


@login_required
def request_cancel(request, pk):
    repair = get_object_or_404(RepairRequest, pk=pk, customer=request.user)
    if not repair.can_customer_edit:
        messages.error(request, "Эту заявку уже нельзя отменить через кабинет.")
        return redirect("request_detail", pk=repair.pk)
    if request.method == "POST":
        repair.status = RepairRequest.Status.CANCELLED
        repair._changed_by = request.user
        repair._history_comment = "Клиент отменил заявку"
        repair.save(update_fields=["status", "updated_at"])
        messages.success(request, "Заявка отменена.")
        return redirect("request_list")
    return render(request, "repairs/request_cancel.html", {"repair": repair})


def staff_required(user):
    return user.is_authenticated and user.is_staff


@user_passes_test(staff_required, login_url="login")
def staff_dashboard(request):
    requests = RepairRequest.objects.all()
    summary = requests.aggregate(
        total=Count("id"),
        total_cost=Sum("estimated_cost"),
        average_cost=Avg("estimated_cost"),
        minimum_cost=Min("estimated_cost"),
        maximum_cost=Max("estimated_cost"),
        today=Count("id", filter=Q(created_at__date=timezone.localdate())),
    )
    by_status = requests.values("status").annotate(total=Count("id")).order_by("status")
    by_category = requests.values("category").annotate(total=Count("id"), price=Sum("estimated_cost")).order_by("-total")
    return render(request, "repairs/staff_dashboard.html", {
        "summary": summary,
        "by_status": by_status,
        "by_category": by_category,
        "recent_requests": requests.select_related("customer")[:5],
        "status_labels": dict(RepairRequest.Status.choices),
        "category_labels": dict(RepairRequest.Category.choices),
    })


@user_passes_test(staff_required, login_url="login")
def staff_request_update(request, pk):
    repair = get_object_or_404(RepairRequest.objects.select_related("customer"), pk=pk)
    form = StaffRepairForm(request.POST or None, instance=repair)
    if request.method == "POST" and form.is_valid():
        changed = form.cleaned_data["status"] != repair.status
        repair = form.save(commit=False)
        repair._changed_by = request.user
        repair._history_comment = repair.master_comment or "Статус изменён мастером"
        repair.save()
        messages.success(request, "Статус обновлён." if changed else "Изменения сохранены.")
        return redirect("request_detail", pk=repair.pk)
    return render(request, "repairs/staff_update.html", {"repair": repair, "form": form})

