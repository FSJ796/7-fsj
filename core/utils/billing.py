"""计费逻辑：全部为纯函数，视图层不写死任何规则。

计费规则：
- 免费 15 分钟（可配置）
- 首小时 5 元，之后 2 元/小时
- 按 15 分钟向上取整
- 单日封顶 30 元
- 跨天按自然日分别计算
"""
import math
from datetime import datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings
from django.utils import timezone

CENT = Decimal('0.01')


def default_rule():
    """从 settings 读取默认规则。"""
    cfg = settings.PARKING
    return {
        'free_minutes': int(cfg['FREE_MINUTES']),
        'unit_minutes': int(cfg['UNIT_MINUTES']),
        'first_hour_price': Decimal(str(cfg['FIRST_HOUR_PRICE'])),
        'extra_hour_price': Decimal(str(cfg['EXTRA_HOUR_PRICE'])),
        'daily_cap': Decimal(str(cfg['DAILY_CAP'])),
    }


def normalize_rule(rule=None):
    """把 BillingRule 模型实例 / dict / None 统一转成普通 dict。"""
    base = default_rule()
    if rule is None:
        return base
    if isinstance(rule, dict):
        for key in base:
            if key in rule and rule[key] is not None:
                base[key] = rule[key]
        return {
            'free_minutes': int(base['free_minutes']),
            'unit_minutes': int(base['unit_minutes']),
            'first_hour_price': Decimal(str(base['first_hour_price'])),
            'extra_hour_price': Decimal(str(base['extra_hour_price'])),
            'daily_cap': Decimal(str(base['daily_cap'])),
        }
    return {
        'free_minutes': int(getattr(rule, 'free_minutes', base['free_minutes'])),
        'unit_minutes': int(getattr(rule, 'unit_minutes', base['unit_minutes'])),
        'first_hour_price': Decimal(str(getattr(rule, 'first_hour_price', base['first_hour_price']))),
        'extra_hour_price': Decimal(str(getattr(rule, 'extra_hour_price', base['extra_hour_price']))),
        'daily_cap': Decimal(str(getattr(rule, 'daily_cap', base['daily_cap']))),
    }


def load_rule():
    """读取数据库中启用的计费规则，未配置时回退到 settings。"""
    from core.models import BillingRule

    return normalize_rule(BillingRule.get_active())


def round_up_minutes(minutes, unit):
    """按计费单位向上取整。"""
    if minutes <= 0:
        return 0
    unit = int(unit) or 15
    return int(math.ceil(float(minutes) / unit)) * unit


def format_duration(minutes):
    """把分钟数格式化为“x小时y分钟”。"""
    minutes = int(minutes)
    hours, mins = divmod(minutes, 60)
    if hours and mins:
        return '%d小时%d分钟' % (hours, mins)
    if hours:
        return '%d小时' % hours
    return '%d分钟' % mins


def split_by_day(start, end):
    """把 [start, end) 区间按自然日切分。"""
    if not start or not end or start >= end:
        return []
    segments = []
    cursor = start
    while cursor < end:
        next_day = datetime.combine(
            cursor.date() + timedelta(days=1), time.min, tzinfo=cursor.tzinfo
        )
        seg_end = min(end, next_day)
        segments.append((cursor, seg_end))
        cursor = seg_end
    return segments


def daily_fee(minutes, cfg):
    """计算单个自然日的费用（分钟数已去除免费时长并向上取整）。"""
    if minutes <= 0:
        return Decimal('0.00')
    unit = cfg['unit_minutes']
    units = round_up_minutes(minutes, unit) // unit
    first_units = max(int(60 // unit), 1)
    if units <= first_units:
        fee = cfg['first_hour_price']
    else:
        extra_units = Decimal(units - first_units)
        fee = cfg['first_hour_price'] + extra_units * cfg['extra_hour_price'] * Decimal(unit) / Decimal(60)
    if fee > cfg['daily_cap']:
        fee = cfg['daily_cap']
    return fee.quantize(CENT, rounding=ROUND_HALF_UP)


def _to_local(value):
    """把时间统一转换到本地时区，保证“自然日”按本地日期切分。"""
    if value is None:
        return None
    if timezone.is_aware(value):
        return timezone.localtime(value)
    return value


def calculate_fee(entry_time, exit_time, rule=None):
    """计算停车费用。

    返回 dict:
        amount           应收金额 Decimal
        duration_minutes 总停车分钟数
        is_free          是否免费
        detail           计费明细文本
        days             每日明细列表
    """
    cfg = normalize_rule(rule)
    entry_time = _to_local(entry_time)
    exit_time = _to_local(exit_time)
    if entry_time is None:
        entry_time = exit_time
    if exit_time is None:
        exit_time = entry_time

    if exit_time < entry_time:
        entry_time, exit_time = exit_time, entry_time

    total_seconds = (exit_time - entry_time).total_seconds()
    total_minutes = int(math.ceil(total_seconds / 60.0)) if total_seconds > 0 else 0

    if total_minutes <= cfg['free_minutes']:
        detail = '停车%s，未超过%d分钟免费时长，免收停车费' % (
            format_duration(total_minutes), cfg['free_minutes']
        )
        return {
            'amount': Decimal('0.00'),
            'duration_minutes': total_minutes,
            'is_free': True,
            'detail': detail,
            'days': [],
        }

    free_left = cfg['free_minutes']
    days = []
    total = Decimal('0.00')
    for index, (seg_start, seg_end) in enumerate(split_by_day(entry_time, exit_time)):
        seg_seconds = (seg_end - seg_start).total_seconds()
        seg_minutes = int(math.ceil(seg_seconds / 60.0))
        free_deduct = 0
        if index == 0 and free_left:
            free_deduct = min(free_left, seg_minutes)
            seg_minutes -= free_deduct
            free_left -= free_deduct
        billable = round_up_minutes(seg_minutes, cfg['unit_minutes']) if seg_minutes > 0 else 0
        fee = daily_fee(billable, cfg)
        if billable <= 0:
            continue
        first_units = max(int(60 // cfg['unit_minutes']), 1)
        units = billable // cfg['unit_minutes']
        if units <= first_units:
            formula = '首小时%0.2f元' % cfg['first_hour_price']
        else:
            extra = (units - first_units) * cfg['extra_hour_price'] * Decimal(cfg['unit_minutes']) / Decimal(60)
            formula = '首小时%0.2f元+后续%0.2f元' % (cfg['first_hour_price'], extra)
        end_label = seg_end.strftime('%H:%M') if seg_end.date() == seg_start.date() \
            else seg_end.strftime('%m-%d %H:%M')
        days.append({
            'date': seg_start.date(),
            'start': seg_start,
            'end': seg_end,
            'minutes': billable,
            'fee': fee,
            'text': '%s %s~%s：计费%d分钟，%s，小计%0.2f元' % (
                seg_start.strftime('%m-%d'),
                seg_start.strftime('%H:%M'),
                end_label,
                billable,
                formula,
                fee,
            ),
        })
        total += fee

    total = total.quantize(CENT, rounding=ROUND_HALF_UP)
    detail = '停车%s（免费%d分钟），按%d分钟向上取整计费；' % (
        format_duration(total_minutes), cfg['free_minutes'], cfg['unit_minutes']
    )
    detail += '；'.join(day['text'] for day in days)
    detail += '；合计%.2f元（单日封顶%.2f元）' % (total, cfg['daily_cap'])

    return {
        'amount': total,
        'duration_minutes': total_minutes,
        'is_free': total == 0,
        'detail': detail,
        'days': days,
    }
