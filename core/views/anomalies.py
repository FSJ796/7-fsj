"""异常台账：查看与标记处理。"""
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.decorators import ajax_login_required
from core.models import Anomaly, OperationLog, ParkingRecord
from core.utils.response import ok

PAGE_SIZE = 15


def check_overtime_records():
    """扫描长时间未出场的记录，生成“超时未出场”异常（幂等）。"""
    hours = settings.PARKING['OVERTIME_HOURS']
    deadline = timezone.now() - timedelta(hours=hours)
    created = 0
    records = ParkingRecord.objects.filter(
        status=ParkingRecord.STATUS_IN, entry_time__lt=deadline
    )[:200]
    for record in records:
        if record.anomalies.filter(anomaly_type=Anomaly.TYPE_OVERTIME).exists():
            continue
        Anomaly.objects.create(
            record=record, plate_no=record.plate_no, anomaly_type=Anomaly.TYPE_OVERTIME,
            description='入场已超过 %d 小时仍未出场，请核实' % hours,
        )
        created += 1
    return created


@login_required
def anomaly_list(request):
    check_overtime_records()
    anomaly_type = (request.GET.get('type') or '').strip()
    status = (request.GET.get('status') or '').strip()

    queryset = Anomaly.objects.select_related('record', 'handler').all()
    if anomaly_type:
        queryset = queryset.filter(anomaly_type=anomaly_type)
    if status:
        queryset = queryset.filter(status=status)

    paginator = Paginator(queryset, PAGE_SIZE)
    page = paginator.get_page(request.GET.get('page') or 1)
    params = request.GET.copy()
    params.pop('page', None)
    return render(request, 'anomaly/list.html', {
        'page_obj': page,
        'type_choices': Anomaly.TYPE_CHOICES,
        'status_choices': Anomaly.STATUS_CHOICES,
        'current_type': anomaly_type,
        'current_status': status,
        'querystring': params.urlencode(),
        'total_count': paginator.count,
        'pending_count': Anomaly.objects.filter(status=Anomaly.STATUS_PENDING).count(),
    })


@ajax_login_required
@require_POST
def anomaly_handle(request):
    anomaly = get_object_or_404(Anomaly, pk=request.POST.get('id'))
    if anomaly.status == Anomaly.STATUS_DONE:
        return ok(message='该异常已处理')

    anomaly.status = Anomaly.STATUS_DONE
    anomaly.handler = request.user
    anomaly.handled_at = timezone.now()
    anomaly.save(update_fields=['status', 'handler', 'handled_at'])
    OperationLog.objects.create(
        operator=request.user, action='处理异常', target=anomaly.plate_no,
        detail='%s：%s' % (anomaly.anomaly_type, anomaly.description[:100]),
    )
    return ok({
        'handled_at': timezone.localtime(anomaly.handled_at).strftime('%Y-%m-%d %H:%M'),
        'handler': request.user.get_full_name() or request.user.username,
    }, '异常已标记处理')
