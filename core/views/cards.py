"""月卡管理：列表、弹窗增改删、Excel 批量导入。"""
import datetime
from decimal import Decimal, InvalidOperation

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from openpyxl import load_workbook

from core.decorators import admin_required, ajax_login_required
from core.forms import MonthlyCardForm
from core.models import MonthlyCard, OperationLog, Vehicle
from core.utils.response import fail, ok

PAGE_SIZE = 8


def _filtered_queryset(request):
    keyword = (request.GET.get('keyword') or '').strip()
    status = (request.GET.get('status') or '').strip()
    queryset = MonthlyCard.objects.select_related('vehicle')
    if keyword:
        queryset = queryset.filter(
            Q(vehicle__plate_no__icontains=keyword)
            | Q(vehicle__owner__icontains=keyword)
            | Q(vehicle__phone__icontains=keyword)
        )
    if status:
        queryset = queryset.filter(status=status)
    return queryset, keyword, status


@login_required
def card_list(request):
    queryset, keyword, status = _filtered_queryset(request)
    paginator = Paginator(queryset, PAGE_SIZE)
    page = paginator.get_page(request.GET.get('page') or 1)
    return render(request, 'card/list.html', {
        'page_obj': page,
        'keyword': keyword,
        'status': status,
        'vehicles': Vehicle.objects.order_by('plate_no'),
        'today': timezone.localdate(),
    })


@login_required
def card_table(request):
    queryset, keyword, status = _filtered_queryset(request)
    paginator = Paginator(queryset, PAGE_SIZE)
    page = paginator.get_page(request.GET.get('page') or 1)
    return render(request, 'card/_table.html', {
        'page_obj': page,
        'keyword': keyword,
        'status': status,
        'today': timezone.localdate(),
    })


@ajax_login_required
def card_detail(request, pk):
    card = get_object_or_404(MonthlyCard, pk=pk)
    return ok({
        'id': card.pk,
        'vehicle': card.vehicle_id,
        'start_date': card.start_date.strftime('%Y-%m-%d'),
        'end_date': card.end_date.strftime('%Y-%m-%d'),
        'amount': str(card.amount),
        'status': card.status,
        'remark': card.remark,
    })


@ajax_login_required
@admin_required
@require_POST
def card_save(request):
    pk = request.POST.get('id') or ''
    instance = get_object_or_404(MonthlyCard, pk=pk) if pk else None
    form = MonthlyCardForm(request.POST, instance=instance)
    if not form.is_valid():
        return fail('表单校验未通过', {k: [str(m) for m in v] for k, v in form.errors.items()})
    card = form.save()
    OperationLog.objects.create(
        operator=request.user,
        action='编辑月卡' if instance else '新增月卡',
        target=card.vehicle.plate_no,
        detail='%s ~ %s，金额 %s 元' % (card.start_date, card.end_date, card.amount),
    )
    return ok({'id': card.pk}, '保存成功')


@ajax_login_required
@admin_required
@require_POST
def card_delete(request):
    card = get_object_or_404(MonthlyCard, pk=request.POST.get('id'))
    plate_no = card.vehicle.plate_no
    card.delete()
    OperationLog.objects.create(
        operator=request.user, action='删除月卡', target=plate_no, detail='删除月卡记录'
    )
    return ok(message='删除成功')


def _parse_date(value):
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    if isinstance(value, str):
        value = value.strip().replace('/', '-')
        for fmt in ('%Y-%m-%d', '%Y/%m/%d', '%Y.%m.%d'):
            try:
                return datetime.datetime.strptime(value, fmt).date()
            except ValueError:
                continue
    return None


@ajax_login_required
@admin_required
@require_POST
def card_import(request):
    upload = request.FILES.get('file')
    if not upload:
        return fail('请选择要导入的 Excel 文件')
    if not upload.name.lower().endswith(('.xlsx', '.xlsm')):
        return fail('仅支持 .xlsx 格式的 Excel 文件')

    try:
        workbook = load_workbook(upload, data_only=True)
    except Exception:  # noqa: BLE001 文件损坏等
        return fail('无法解析 Excel 文件，请检查文件格式')

    sheet = workbook.active
    success, skipped, errors = 0, 0, []
    today = timezone.localdate()

    for row_index, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
        if not row or all(cell is None for cell in row):
            continue
        plate_no = str(row[0]).strip().replace('·', '').replace(' ', '').upper() if row[0] else ''
        start_date = _parse_date(row[1]) if len(row) > 1 else None
        end_date = _parse_date(row[2]) if len(row) > 2 else None
        amount_raw = row[3] if len(row) > 3 else 0

        if not plate_no:
            errors.append('第%d行：车牌号为空' % row_index)
            continue
        if not start_date or not end_date:
            errors.append('第%d行：日期格式不正确（应为 2026-01-01）' % row_index)
            continue
        if end_date < start_date:
            errors.append('第%d行：到期日期早于生效日期' % row_index)
            continue

        vehicle = Vehicle.objects.filter(plate_no=plate_no).first()
        if vehicle is None:
            errors.append('第%d行：车牌 %s 无车辆档案，请先建档' % (row_index, plate_no))
            continue
        if vehicle.cards.filter(
            status='生效中', start_date__lte=end_date, end_date__gte=max(today, start_date)
        ).exists():
            skipped += 1
            continue

        try:
            amount = Decimal(str(amount_raw or 0))
            if amount < 0:
                raise InvalidOperation
        except (InvalidOperation, ValueError):
            amount = Decimal('0.00')

        MonthlyCard.objects.create(
            vehicle=vehicle, start_date=start_date, end_date=end_date,
            amount=amount, status='生效中', remark='Excel 批量导入',
        )
        success += 1

    OperationLog.objects.create(
        operator=request.user, action='导入月卡', target=upload.name,
        detail='成功 %d 条，跳过 %d 条，失败 %d 条' % (success, skipped, len(errors)),
    )
    return ok({
        'success': success,
        'skipped': skipped,
        'failed': len(errors),
        'errors': errors[:20],
    }, '导入完成：成功 %d 条，跳过 %d 条，失败 %d 条' % (success, skipped, len(errors)))
