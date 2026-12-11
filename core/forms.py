"""表单：ModelForm 校验 + 字段级错误。"""
import re

from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.models import BillingRule, MonthlyCard, ParkingLot, Vehicle

PLATE_PATTERN = re.compile(
    r'^[京津沪渝冀豫云辽黑湘皖鲁新苏浙赣鄂桂甘晋蒙陕吉闽贵粤青藏川宁琼]'
    r'[A-Z][A-HJ-NP-Z0-9]{5,6}$'
)


def normalize_plate(value):
    if not value:
        return ''
    return value.strip().replace('·', '').replace(' ', '').replace('-', '').upper()


def validate_plate(value):
    plate = normalize_plate(value)
    if not PLATE_PATTERN.match(plate):
        raise ValidationError('车牌号格式不正确，请输入如“京A12345”的规范车牌')
    return plate


class VehicleForm(forms.ModelForm):
    class Meta:
        model = Vehicle
        fields = ['plate_no', 'owner', 'phone', 'car_type', 'photo', 'status']
        widgets = {
            'plate_no': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '如 京A12345'}),
            'owner': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '车主姓名'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '11 位手机号'}),
            'car_type': forms.Select(attrs={'class': 'form-select'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'photo': forms.ClearableFileInput(attrs={'class': 'form-control'}),
        }

    def clean_plate_no(self):
        plate = validate_plate(self.cleaned_data.get('plate_no'))
        queryset = Vehicle.objects.filter(plate_no=plate)
        if self.instance.pk:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise ValidationError('该车牌已存在车辆档案')
        return plate

    def clean_phone(self):
        phone = (self.cleaned_data.get('phone') or '').strip()
        if not re.match(r'^1[3-9]\d{9}$', phone):
            raise ValidationError('请输入正确的 11 位手机号')
        return phone

    def clean_owner(self):
        owner = (self.cleaned_data.get('owner') or '').strip()
        if len(owner) < 2:
            raise ValidationError('车主姓名至少 2 个字符')
        return owner


class MonthlyCardForm(forms.ModelForm):
    class Meta:
        model = MonthlyCard
        fields = ['vehicle', 'start_date', 'end_date', 'amount', 'status', 'remark']
        widgets = {
            'vehicle': forms.Select(attrs={'class': 'form-select'}),
            'start_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'end_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'remark': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '选填'}),
        }

    def clean(self):
        cleaned = super().clean()
        start = cleaned.get('start_date')
        end = cleaned.get('end_date')
        if start and end and end < start:
            self.add_error('end_date', '到期日期不能早于生效日期')
        if end and end < timezone.localdate() and cleaned.get('status') == '生效中':
            self.add_error('end_date', '到期日期已过，不能设置为生效中')
        return cleaned


class BillingRuleForm(forms.ModelForm):
    class Meta:
        model = BillingRule
        fields = ['name', 'free_minutes', 'unit_minutes', 'first_hour_price',
                  'extra_hour_price', 'daily_cap', 'is_active']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'free_minutes': forms.NumberInput(attrs={'class': 'form-control', 'min': '0'}),
            'unit_minutes': forms.NumberInput(attrs={'class': 'form-control', 'min': '1', 'max': '60'}),
            'first_hour_price': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0'}),
            'extra_hour_price': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0'}),
            'daily_cap': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class ParkingLotForm(forms.ModelForm):
    class Meta:
        model = ParkingLot
        fields = ['name', 'total_spaces', 'address']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'total_spaces': forms.NumberInput(attrs={'class': 'form-control', 'min': '1'}),
            'address': forms.TextInput(attrs={'class': 'form-control'}),
        }
