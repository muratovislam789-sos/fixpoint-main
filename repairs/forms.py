from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .models import RepairRequest

User = get_user_model()


class LoginForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"


class RegistrationForm(UserCreationForm):
    first_name = forms.CharField(label="Имя", max_length=150)
    email = forms.EmailField(label="Электронная почта")

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Логин"
        self.fields["password1"].label = "Пароль"
        self.fields["password2"].label = "Повторите пароль"
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"


class RepairRequestForm(forms.ModelForm):
    class Meta:
        model = RepairRequest
        fields = ("category", "device_model", "serial_number", "issue_description")
        widgets = {
            "category": forms.Select(attrs={"class": "form-control"}),
            "device_model": forms.TextInput(attrs={"class": "form-control", "placeholder": "Например, iPhone 14"}),
            "serial_number": forms.TextInput(attrs={"class": "form-control", "placeholder": "Необязательно"}),
            "issue_description": forms.Textarea(attrs={"class": "form-control", "rows": 5, "placeholder": "Опишите неисправность"}),
        }

    def clean_device_model(self):
        value = self.cleaned_data["device_model"].strip()
        if len(value) < 2:
            raise forms.ValidationError("Укажите модель устройства.")
        return value

    def clean_issue_description(self):
        value = self.cleaned_data["issue_description"].strip()
        if len(value) < 20:
            raise forms.ValidationError("Опишите проблему минимум в 20 символах.")
        return value


class StaffRepairForm(forms.ModelForm):
    class Meta:
        model = RepairRequest
        fields = ("status", "estimated_cost", "master_comment")
        widgets = {
            "status": forms.Select(attrs={"class": "form-control"}),
            "estimated_cost": forms.NumberInput(attrs={"class": "form-control", "min": "0", "step": "0.01"}),
            "master_comment": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
        }

