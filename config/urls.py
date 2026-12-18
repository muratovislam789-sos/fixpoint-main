from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path

from repairs import views
from repairs.forms import LoginForm

admin.site.site_header = "FixPoint — сервисный центр"
admin.site.site_title = "FixPoint Admin"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", views.home, name="home"),
    path("accounts/register/", views.register, name="register"),
    path("accounts/login/", auth_views.LoginView.as_view(template_name="registration/login.html", authentication_form=LoginForm), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("account/", views.dashboard, name="dashboard"),
    path("requests/", views.CustomerRequestListView.as_view(), name="request_list"),
    path("requests/new/", views.request_create, name="request_create"),
    path("requests/<int:pk>/", views.RequestDetailView.as_view(), name="request_detail"),
    path("requests/<int:pk>/edit/", views.request_edit, name="request_edit"),
    path("requests/<int:pk>/cancel/", views.request_cancel, name="request_cancel"),
    path("master/", views.staff_dashboard, name="staff_dashboard"),
    path("master/requests/", views.StaffRequestListView.as_view(), name="staff_request_list"),
    path("master/requests/<int:pk>/update/", views.staff_request_update, name="staff_request_update"),
]

