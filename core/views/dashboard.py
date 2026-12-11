"""统计看板：指标卡 + 收入趋势 / 车型分布 / 24 小时进场分布。"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db.models import Count, Sum
from django.db.models.functions import ExtractHour, TruncDate
from django.shortcuts import render
from django.utils import timezone

from core.models import Anomaly, ParkingLot, ParkingRecord, Vehicle
from core.utils.response import ok


@login_required
def dashboard(request):
    return render(request, 'dashboard.html', {
        'active_menu': 'dashboard',
    })


@login_required
def dashboard_data(request):
    today = timezone.localdate()
    lot = ParkingLot.get_default()
    queryset = ParkingRecord.objects.all()

    today_entry = queryset.filter(entry_time__date=today).count()
    today_exit = queryset.filter(exit_time__date=today).count()
    in_count = queryset.filter(status=ParkingRecord.STATUS_IN).count()
    total_spaces = lot.total_spaces if lot else 0
    revenue = queryset.filter(exit_time__date=today).aggregate(total=Sum('amount'))['total'] or Decimal('0')
    pending_anomaly = Anomaly.objects.filter(status=Anomaly.STATUS_PENDING).count()
    monthly_count = Vehicle.objects.filter(
        cards__status='生效中', cards__start_date__lte=today, cards__end_date__gte=today
    ).distinct().count()

    # 近 7 日收入趋势
    start = today - timedelta(days=6)
    income_rows = (
        queryset.filter(exit_time__date__gte=start)
        .annotate(day=TruncDate('exit_time'))
        .values('day')
        .annotate(total=Sum('amount'))
        .order_by('day')
    )
    income_map = {row['day']: float(row['total'] or 0) for row in income_rows}
    income_series = []
    for offset in range(7):
        day = start + timedelta(days=offset)
        income_series.append({
            'date': day.strftime('%m-%d'),
            'full_date': day.strftime('%Y-%m-%d'),
            'value': round(income_map.get(day, 0.0), 2),
        })

    # 近 30 日车型分布
    car_rows = (
        queryset.filter(entry_time__date__gte=today - timedelta(days=29))
        .values('vehicle__car_type')
        .annotate(count=Count('id'))
    )
    car_type_data, unregistered = [], 0
    for row in car_rows:
        if row['vehicle__car_type']:
            car_type_data.append({'name': row['vehicle__car_type'], 'value': row['count']})
        else:
            unregistered += row['count']
    if unregistered:
        car_type_data.append({'name': '未建档车辆', 'value': unregistered})

    # 近 7 日 24 小时进场分布
    hour_rows = (
        queryset.filter(entry_time__date__gte=start)
        .annotate(hour=ExtractHour('entry_time'))
        .values('hour')
        .annotate(count=Count('id'))
    )
    hours = [0] * 24
    for row in hour_rows:
        hours[int(row['hour'])] = row['count']

    return ok({
        'metrics': {
            'today_entry': today_entry,
            'today_exit': today_exit,
            'in_count': in_count,
            'total_spaces': total_spaces,
            'occupancy_rate': round(in_count * 100.0 / total_spaces, 1) if total_spaces else 0,
            'today_revenue': round(float(revenue), 2),
            'pending_anomaly': pending_anomaly,
            'monthly_count': monthly_count,
        },
        'income_trend': income_series,
        'car_type': car_type_data,
        'hour_distribution': hours,
        'updated_at': timezone.localtime().strftime('%Y-%m-%d %H:%M:%S'),
    })
