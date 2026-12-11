"""停车记录台账：筛选、分页、Excel 导出。"""
import datetime

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from core.models import ParkingRecord

PAGE_SIZE = 15


def _filtered_queryset(request):
    plate = (request.GET.get('plate') or '').strip()
    status = (request.GET.get('status') or '').strip()
    date_from = (request.GET.get('date_from') or '').strip()
    date_to = (request.GET.get('date_to') or '').strip()

    queryset = ParkingRecord.objects.select_related('vehicle', 'operator').all()
    if plate:
        queryset = queryset.filter(plate_no__icontains=plate)
    if status:
        queryset = queryset.filter(status=status)
    if date_from:
        queryset = queryset.filter(entry_time__date__gte=date_from)
    if date_to:
        queryset = queryset.filter(entry_time__date__lte=date_to)
    return queryset, {'plate': plate, 'status': status, 'date_from': date_from, 'date_to': date_to}


def _querystring(request):
    params = request.GET.copy()
    params.pop('page', None)
    return params.urlencode()


@login_required
def record_list(request):
    queryset, filters = _filtered_queryset(request)
    paginator = Paginator(queryset, PAGE_SIZE)
    page = paginator.get_page(request.GET.get('page') or 1)
    return render(request, 'record/list.html', {
        'page_obj': page,
        'filters': filters,
        'status_choices': ParkingRecord.STATUS_CHOICES,
        'querystring': _querystring(request),
        'total_count': paginator.count,
        'today': timezone.localdate().strftime('%Y-%m-%d'),
    })


@login_required
def record_export(request):
    queryset, filters = _filtered_queryset(request)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = '停车记录'

    headers = ['车牌号', '车主', '入场时间', '出场时间', '时长(分钟)', '金额(元)',
               '状态', '计费明细', '来源', '识别置信度', '操作员']
    sheet.append(headers)
    header_fill = PatternFill('solid', fgColor='1F6FEB')
    for cell in sheet[1]:
        cell.font = Font(bold=True, color='FFFFFF')
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal='center', vertical='center')

    for record in queryset[:5000]:
        sheet.append([
            record.plate_no,
            record.vehicle.owner if record.vehicle else '',
            timezone.localtime(record.entry_time).strftime('%Y-%m-%d %H:%M:%S'),
            timezone.localtime(record.exit_time).strftime('%Y-%m-%d %H:%M:%S') if record.exit_time else '',
            record.duration_minutes,
            float(record.amount),
            record.get_status_display(),
            record.billing_detail,
            record.source,
            round(record.exit_confidence or record.entry_confidence or 0, 4),
            record.operator.username if record.operator else '',
        ])

    widths = [12, 10, 20, 20, 10, 10, 10, 60, 8, 12, 10]
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[sheet.cell(row=1, column=index).column_letter].width = width

    filename = '停车记录_%s.xlsx' % datetime.datetime.now().strftime('%Y%m%d%H%M%S')
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = "attachment; filename*=UTF-8''%s" % filename
    workbook.save(response)
    return response


@login_required
def record_detail(request, pk):
    """记录详情（含异常与抓拍图），供列表弹窗展示。"""
    record = get_object_or_404(
        ParkingRecord.objects.select_related('vehicle', 'operator'), pk=pk
    )
    anomalies = record.anomalies.all()
    return render(request, 'record/_detail.html', {
        'record': record,
        'anomalies': anomalies,
    })
