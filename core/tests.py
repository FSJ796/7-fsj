from datetime import datetime, timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from core.forms import VehicleForm
from core.models import BillingRule
from core.utils import billing


class BillingTestCase(TestCase):
    """计费规则单元测试：免费时长、首小时、进位、封顶、跨天。"""

    def setUp(self):
        self.rule = {
            'free_minutes': 15,
            'unit_minutes': 15,
            'first_hour_price': Decimal('5.00'),
            'extra_hour_price': Decimal('2.00'),
            'daily_cap': Decimal('30.00'),
        }

    def test_free_within_15_minutes(self):
        start = datetime(2026, 12, 11, 8, 0)
        result = billing.calculate_fee(start, start + timedelta(minutes=15), self.rule)
        self.assertEqual(result['amount'], Decimal('0.00'))
        self.assertTrue(result['is_free'])

    def test_partial_hour_rounds_up_to_first_hour(self):
        start = datetime(2026, 12, 11, 8, 0)
        result = billing.calculate_fee(start, start + timedelta(minutes=16), self.rule)
        self.assertEqual(result['amount'], Decimal('5.00'))

    def test_exactly_one_hour(self):
        start = datetime(2026, 12, 11, 8, 0)
        result = billing.calculate_fee(start, start + timedelta(hours=1), self.rule)
        self.assertEqual(result['amount'], Decimal('5.00'))

    def test_one_and_half_hour(self):
        start = datetime(2026, 12, 11, 8, 0)
        result = billing.calculate_fee(start, start + timedelta(minutes=105), self.rule)
        # 105 - 15 免费 = 90 分钟；首小时 5 元 + 半小时 1 元
        self.assertEqual(result['amount'], Decimal('6.00'))

    def test_two_hours(self):
        start = datetime(2026, 12, 11, 8, 0)
        result = billing.calculate_fee(start, start + timedelta(hours=2, minutes=15), self.rule)
        self.assertEqual(result['amount'], Decimal('7.00'))

    def test_daily_cap(self):
        start = datetime(2026, 12, 11, 8, 0)
        result = billing.calculate_fee(start, start + timedelta(hours=15), self.rule)
        self.assertEqual(result['amount'], Decimal('30.00'))

    def test_cross_day(self):
        start = datetime(2026, 12, 11, 20, 0)
        result = billing.calculate_fee(start, start + timedelta(hours=6), self.rule)
        # 第一天 4 小时：240-15=225 分钟 -> 10.5 元；第二天 2 小时 -> 7 元
        self.assertEqual(result['amount'], Decimal('17.50'))
        self.assertEqual(len(result['days']), 2)

    def test_round_up_units(self):
        self.assertEqual(billing.round_up_minutes(16, 15), 30)
        self.assertEqual(billing.round_up_minutes(15, 15), 15)
        self.assertEqual(billing.round_up_minutes(0, 15), 0)

    def test_rule_from_model_instance(self):
        rule = BillingRule(free_minutes=30, unit_minutes=15, first_hour_price=Decimal('5'),
                           extra_hour_price=Decimal('2'), daily_cap=Decimal('30'))
        start = datetime(2026, 12, 11, 8, 0)
        result = billing.calculate_fee(start, start + timedelta(minutes=30), rule)
        self.assertEqual(result['amount'], Decimal('0.00'))


class VehicleFormTestCase(TestCase):
    def test_invalid_plate_rejected(self):
        form = VehicleForm(data={
            'plate_no': 'ABC123', 'owner': '测试用户', 'phone': '13800001111',
            'car_type': '小型车', 'status': '正常',
        })
        self.assertFalse(form.is_valid())
        self.assertIn('plate_no', form.errors)

    def test_valid_plate_normalized(self):
        form = VehicleForm(data={
            'plate_no': '京a12345', 'owner': '测试用户', 'phone': '13800001111',
            'car_type': '小型车', 'status': '正常',
        })
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data['plate_no'], '京A12345')


class PageAccessTestCase(TestCase):
    def test_anonymous_redirected_to_login(self):
        response = self.client.get('/records/')
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response['Location'].startswith('/login/'))

    def test_captcha_renders_png(self):
        response = self.client.get('/captcha/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'image/png')
