from django.conf import settings
from django.db import models
from django.utils import timezone


class ParkingLot(models.Model):
    """停车场（车场）基础信息。"""

    name = models.CharField('车场名称', max_length=64)
    total_spaces = models.PositiveIntegerField('总车位数', default=100)
    address = models.CharField('地址', max_length=200, blank=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        db_table = 'parking_lot'
        verbose_name = '停车场'
        verbose_name_plural = '停车场'

    def __str__(self):
        return self.name

    @classmethod
    def get_default(cls):
        return cls.objects.order_by('id').first()

    def occupied_count(self):
        return ParkingRecord.objects.filter(status=ParkingRecord.STATUS_IN).count()

    def free_count(self):
        return max(self.total_spaces - self.occupied_count(), 0)

    def is_full(self):
        return self.occupied_count() >= self.total_spaces

    def occupancy_rate(self):
        if not self.total_spaces:
            return 0.0
        return round(self.occupied_count() * 100.0 / self.total_spaces, 1)


class Vehicle(models.Model):
    """车辆档案。"""

    CAR_TYPE_CHOICES = [
        ('小型车', '小型车'),
        ('中型车', '中型车'),
        ('大型车', '大型车'),
        ('新能源', '新能源'),
    ]
    STATUS_CHOICES = [('正常', '正常'), ('禁用', '禁用')]

    plate_no = models.CharField('车牌号', max_length=10, unique=True)
    owner = models.CharField('车主姓名', max_length=32)
    phone = models.CharField('手机号', max_length=11)
    car_type = models.CharField('车型', max_length=10, choices=CAR_TYPE_CHOICES, default='小型车')
    photo = models.ImageField('车辆照片', upload_to='vehicles/%Y%m/', blank=True, null=True)
    status = models.CharField('状态', max_length=8, choices=STATUS_CHOICES, default='正常')
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        db_table = 'vehicle'
        verbose_name = '车辆'
        verbose_name_plural = '车辆'
        ordering = ['-created_at']

    def __str__(self):
        return self.plate_no

    def valid_card(self, at=None):
        at = at or timezone.localdate()
        return self.cards.filter(
            status='生效中', start_date__lte=at, end_date__gte=at
        ).order_by('-end_date').first()

    def has_valid_card(self, at=None):
        return self.valid_card(at) is not None


class MonthlyCard(models.Model):
    """月卡，关联车辆。"""

    STATUS_CHOICES = [('生效中', '生效中'), ('已停用', '已停用')]

    vehicle = models.ForeignKey(
        Vehicle, verbose_name='车辆', on_delete=models.CASCADE, related_name='cards'
    )
    start_date = models.DateField('生效日期')
    end_date = models.DateField('到期日期')
    amount = models.DecimalField('金额(元)', max_digits=8, decimal_places=2, default=0)
    status = models.CharField('状态', max_length=8, choices=STATUS_CHOICES, default='生效中')
    remark = models.CharField('备注', max_length=200, blank=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        db_table = 'monthly_card'
        verbose_name = '月卡'
        verbose_name_plural = '月卡'
        ordering = ['-created_at']

    def __str__(self):
        return '%s(%s~%s)' % (self.vehicle.plate_no, self.start_date, self.end_date)

    def is_valid(self, at=None):
        at = at or timezone.localdate()
        return self.status == '生效中' and self.start_date <= at <= self.end_date

    def is_expired(self):
        return self.end_date < timezone.localdate()


class BillingRule(models.Model):
    """计费规则，可在后台配置，视图层不写死规则。"""

    name = models.CharField('规则名称', max_length=64, default='默认计费规则')
    free_minutes = models.PositiveIntegerField('免费时长(分钟)', default=15)
    unit_minutes = models.PositiveIntegerField('计费单位(分钟)', default=15)
    first_hour_price = models.DecimalField('首小时单价(元)', max_digits=8, decimal_places=2, default=5)
    extra_hour_price = models.DecimalField('后续每小时单价(元)', max_digits=8, decimal_places=2, default=2)
    daily_cap = models.DecimalField('单日封顶(元)', max_digits=8, decimal_places=2, default=30)
    is_active = models.BooleanField('是否启用', default=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        db_table = 'billing_rule'
        verbose_name = '计费规则'
        verbose_name_plural = '计费规则'

    def __str__(self):
        return self.name

    @classmethod
    def get_active(cls):
        return cls.objects.filter(is_active=True).order_by('-updated_at').first()


class ParkingRecord(models.Model):
    """停车记录（进场/出场台账）。"""

    STATUS_IN = '在场'
    STATUS_PAID = '已收费'
    STATUS_FREE = '免费'
    STATUS_MONTHLY = '月卡'
    STATUS_ABNORMAL = '异常'
    STATUS_CHOICES = [
        (STATUS_IN, '在场'),
        (STATUS_PAID, '已收费'),
        (STATUS_FREE, '免费'),
        (STATUS_MONTHLY, '月卡'),
        (STATUS_ABNORMAL, '异常'),
    ]
    SOURCE_CHOICES = [('识别', '识别'), ('人工', '人工')]

    plate_no = models.CharField('车牌号', max_length=10, db_index=True)
    vehicle = models.ForeignKey(
        Vehicle, verbose_name='车辆档案', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='records'
    )
    lot = models.ForeignKey(
        ParkingLot, verbose_name='车场', on_delete=models.SET_NULL, null=True, blank=True
    )
    entry_time = models.DateTimeField('入场时间', db_index=True)
    exit_time = models.DateTimeField('出场时间', null=True, blank=True)
    duration_minutes = models.IntegerField('停车时长(分钟)', default=0)
    amount = models.DecimalField('应收金额(元)', max_digits=8, decimal_places=2, default=0)
    billing_detail = models.TextField('计费明细', blank=True)
    status = models.CharField('状态', max_length=8, choices=STATUS_CHOICES, default=STATUS_IN)
    entry_image = models.ImageField('入场抓拍图', upload_to='entry/%Y%m/', blank=True, null=True)
    exit_image = models.ImageField('出场抓拍图', upload_to='exit/%Y%m/', blank=True, null=True)
    entry_confidence = models.FloatField('入场识别置信度', default=0)
    exit_confidence = models.FloatField('出场识别置信度', default=0)
    source = models.CharField('来源', max_length=8, choices=SOURCE_CHOICES, default='识别')
    operator = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name='操作员', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='parking_records'
    )
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        db_table = 'parking_record'
        verbose_name = '停车记录'
        verbose_name_plural = '停车记录'
        ordering = ['-entry_time']
        indexes = [models.Index(fields=['plate_no', 'status'])]

    def __str__(self):
        return '%s %s' % (self.plate_no, self.entry_time.strftime('%Y-%m-%d %H:%M'))

    @property
    def is_open(self):
        return self.status == self.STATUS_IN


class Anomaly(models.Model):
    """异常台账。"""

    TYPE_NO_ENTRY = '无入场记录'
    TYPE_DUPLICATE = '重复入场'
    TYPE_OVERTIME = '超时未出场'
    TYPE_LOW_CONFIDENCE = '识别低置信'
    TYPE_LOT_FULL = '车位已满'
    TYPE_CHOICES = [
        (TYPE_NO_ENTRY, '无入场记录'),
        (TYPE_DUPLICATE, '重复入场'),
        (TYPE_OVERTIME, '超时未出场'),
        (TYPE_LOW_CONFIDENCE, '识别低置信'),
        (TYPE_LOT_FULL, '车位已满'),
    ]
    STATUS_PENDING = '待处理'
    STATUS_DONE = '已处理'
    STATUS_CHOICES = [(STATUS_PENDING, '待处理'), (STATUS_DONE, '已处理')]

    record = models.ForeignKey(
        ParkingRecord, verbose_name='关联记录', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='anomalies'
    )
    plate_no = models.CharField('车牌号', max_length=10, blank=True, db_index=True)
    anomaly_type = models.CharField('异常类型', max_length=16, choices=TYPE_CHOICES)
    description = models.CharField('说明', max_length=255, blank=True)
    status = models.CharField('处理状态', max_length=8, choices=STATUS_CHOICES, default=STATUS_PENDING)
    handler = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name='处理人', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='handled_anomalies'
    )
    handled_at = models.DateTimeField('处理时间', null=True, blank=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        db_table = 'anomaly'
        verbose_name = '异常'
        verbose_name_plural = '异常'
        ordering = ['-created_at']

    def __str__(self):
        return '%s-%s' % (self.plate_no, self.anomaly_type)


class OperationLog(models.Model):
    """操作日志：补录、改价、作废、导入等关键动作。"""

    operator = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name='操作人', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='operation_logs'
    )
    action = models.CharField('动作', max_length=32)
    target = models.CharField('操作对象', max_length=64, blank=True)
    detail = models.CharField('明细', max_length=500, blank=True)
    created_at = models.DateTimeField('时间', auto_now_add=True)

    class Meta:
        db_table = 'operation_log'
        verbose_name = '操作日志'
        verbose_name_plural = '操作日志'
        ordering = ['-created_at']

    def __str__(self):
        return '%s-%s' % (self.action, self.target)
