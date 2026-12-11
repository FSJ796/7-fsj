"""初始化演示数据：管理员/收费员账号、车场、计费规则、车辆、月卡与历史停车记录。"""
import random
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from core.models import (
    Anomaly,
    BillingRule,
    MonthlyCard,
    ParkingLot,
    ParkingRecord,
    Vehicle,
)
from core.utils import billing

VEHICLES = [
    ('京A12345', '张伟', '13800001111', '小型车'),
    ('京B23456', '李娜', '13800002222', '小型车'),
    ('京C34567', '王强', '13800003333', '大型车'),
    ('京AD67890', '赵敏', '13800004444', '新能源'),
    ('京E45678', '陈静', '13800005555', '小型车'),
    ('京F56789', '刘洋', '13800006666', '中型车'),
    ('京G67890', '孙悦', '13800007777', '小型车'),
    ('京H78901', '周涛', '13800008888', '新能源'),
]


class Command(BaseCommand):
    help = '初始化智慧停车管理系统演示数据'

    def add_arguments(self, parser):
        parser.add_argument('--reset', action='store_true', help='清空业务数据后重新生成')

    def handle(self, *args, **options):
        if options['reset']:
            ParkingRecord.objects.all().delete()
            Anomaly.objects.all().delete()
            MonthlyCard.objects.all().delete()
            Vehicle.objects.all().delete()
            self.stdout.write(self.style.WARNING('已清空车辆、月卡、记录与异常数据'))

        admin_user, created = User.objects.get_or_create(
            username='admin',
            defaults={'is_staff': True, 'is_superuser': True, 'first_name': '系统管理员'},
        )
        if created:
            admin_user.set_password('admin123')
            admin_user.save()
            self.stdout.write(self.style.SUCCESS('已创建管理员：admin / admin123'))

        cashier, created = User.objects.get_or_create(
            username='cashier', defaults={'first_name': '收费员'},
        )
        if created:
            cashier.set_password('cashier123')
            cashier.save()
            self.stdout.write(self.style.SUCCESS('已创建收费员：cashier / cashier123'))

        lot = ParkingLot.objects.first() or ParkingLot.objects.create(
            name='校园智慧停车场', total_spaces=60, address='人工智能学院东门'
        )
        rule = BillingRule.get_active() or BillingRule.objects.create(
            name='默认计费规则', free_minutes=15, unit_minutes=15,
            first_hour_price=Decimal('5.00'), extra_hour_price=Decimal('2.00'),
            daily_cap=Decimal('30.00'), is_active=True,
        )
        self.stdout.write('车场：%s（%d 个车位），计费规则：%s' % (
            lot.name, lot.total_spaces, rule.name))

        vehicles = []
        for plate, owner, phone, car_type in VEHICLES:
            vehicle, _ = Vehicle.objects.get_or_create(
                plate_no=plate,
                defaults={'owner': owner, 'phone': phone, 'car_type': car_type},
            )
            vehicles.append(vehicle)

        for index, vehicle in enumerate(vehicles[:4]):
            start = timezone.localdate() - timedelta(days=10)
            if not vehicle.cards.filter(status='生效中').exists():
                MonthlyCard.objects.create(
                    vehicle=vehicle, start_date=start,
                    end_date=start + timedelta(days=30 + index * 5),
                    amount=Decimal('300.00'), status='生效中', remark='演示数据',
                )

        if not ParkingRecord.objects.exists():
            self._create_records(vehicles, lot, rule, admin_user, cashier)

        self.stdout.write(self.style.SUCCESS('演示数据初始化完成'))

    def _create_records(self, vehicles, lot, rule, admin_user, cashier):
        now = timezone.now()
        random.seed(2026)
        created = 0
        # 近 7 日已结算记录
        for day_offset in range(7, 0, -1):
            for _ in range(random.randint(3, 7)):
                vehicle = random.choice(vehicles)
                entry = now - timedelta(days=day_offset, hours=random.randint(1, 9),
                                        minutes=random.randint(0, 59))
                stay_minutes = random.choice([25, 40, 65, 95, 130, 210, 300])
                exit_time = entry + timedelta(minutes=stay_minutes)
                fee = billing.calculate_fee(entry, exit_time, rule)
                card = vehicle.valid_card(entry.date())
                if card:
                    status, amount = ParkingRecord.STATUS_MONTHLY, Decimal('0.00')
                    detail = '月卡有效期内免收停车费'
                elif fee['amount'] == 0:
                    status, amount, detail = ParkingRecord.STATUS_FREE, Decimal('0.00'), fee['detail']
                else:
                    status, amount, detail = ParkingRecord.STATUS_PAID, fee['amount'], fee['detail']
                ParkingRecord.objects.create(
                    plate_no=vehicle.plate_no, vehicle=vehicle, lot=lot,
                    entry_time=entry, exit_time=exit_time,
                    duration_minutes=fee['duration_minutes'], amount=amount,
                    billing_detail=detail, status=status,
                    entry_confidence=round(random.uniform(0.86, 0.99), 2),
                    exit_confidence=round(random.uniform(0.86, 0.99), 2),
                    source='识别', operator=cashier,
                )
                created += 1

        # 在场车辆
        for vehicle in vehicles[4:7]:
            ParkingRecord.objects.create(
                plate_no=vehicle.plate_no, vehicle=vehicle, lot=lot,
                entry_time=now - timedelta(hours=random.randint(1, 4)),
                status=ParkingRecord.STATUS_IN,
                entry_confidence=round(random.uniform(0.8, 0.98), 2),
                source='识别', operator=cashier,
            )
            created += 1

        # 一条无入场记录异常与一条重复入场异常
        Anomaly.objects.create(
            plate_no='京A99999', anomaly_type=Anomaly.TYPE_NO_ENTRY,
            description='出场识别未找到该车牌的入场记录，等待人工补录',
        )
        open_record = ParkingRecord.objects.filter(status=ParkingRecord.STATUS_IN).first()
        if open_record:
            Anomaly.objects.create(
                record=open_record, plate_no=open_record.plate_no,
                anomaly_type=Anomaly.TYPE_DUPLICATE,
                description='车辆再次进场时仍在场，记为重复入场',
            )
        self.stdout.write('已生成 %d 条停车记录' % created)
