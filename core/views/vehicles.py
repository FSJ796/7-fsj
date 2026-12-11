"""车辆档案管理：列表、搜索分页、弹窗 Ajax 增改删。"""
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_POST

from core.decorators import admin_required, ajax_login_required
from core.forms import VehicleForm
from core.models import OperationLog, Vehicle
from core.utils.response import fail, ok

PAGE_SIZE = 8


def _filtered_queryset(request):
    keyword = (request.GET.get('keyword') or '').strip()
    queryset = Vehicle.objects.all()
    if keyword:
        queryset = queryset.filter(
            Q(plate_no__icontains=keyword)
            | Q(owner__icontains=keyword)
            | Q(phone__icontains=keyword)
        )
    return queryset, keyword


def _page(queryset, request):
    paginator = Paginator(queryset, PAGE_SIZE)
    return paginator.get_page(request.GET.get('page') or 1)


@login_required
def vehicle_list(request):
    queryset, keyword = _filtered_queryset(request)
    page = _page(queryset, request)
    return render(request, 'vehicle/list.html', {
        'page_obj': page,
        'keyword': keyword,
        'car_types': Vehicle.CAR_TYPE_CHOICES,
    })


@login_required
def vehicle_table(request):
    """局部刷新用的列表片段。"""
    queryset, keyword = _filtered_queryset(request)
    page = _page(queryset, request)
    return render(request, 'vehicle/_table.html', {'page_obj': page, 'keyword': keyword})


@ajax_login_required
def vehicle_detail(request, pk):
    vehicle = get_object_or_404(Vehicle, pk=pk)
    return ok({
        'id': vehicle.pk,
        'plate_no': vehicle.plate_no,
        'owner': vehicle.owner,
        'phone': vehicle.phone,
        'car_type': vehicle.car_type,
        'status': vehicle.status,
        'photo': vehicle.photo.url if vehicle.photo else '',
    })


def _form_errors(form):
    return {field: [str(msg) for msg in messages] for field, messages in form.errors.items()}


@ajax_login_required
@admin_required
@require_POST
def vehicle_save(request):
    pk = request.POST.get('id') or ''
    instance = get_object_or_404(Vehicle, pk=pk) if pk else None
    form = VehicleForm(request.POST, request.FILES, instance=instance)
    if not form.is_valid():
        return fail('表单校验未通过', _form_errors(form))
    vehicle = form.save()
    OperationLog.objects.create(
        operator=request.user,
        action='编辑车辆' if instance else '新增车辆',
        target=vehicle.plate_no,
        detail='车主：%s，车型：%s' % (vehicle.owner, vehicle.car_type),
    )
    return ok({'id': vehicle.pk}, '保存成功')


@ajax_login_required
@admin_required
@require_POST
def vehicle_delete(request):
    pk = request.POST.get('id')
    vehicle = get_object_or_404(Vehicle, pk=pk)
    plate_no = vehicle.plate_no
    vehicle.delete()
    OperationLog.objects.create(
        operator=request.user, action='删除车辆', target=plate_no, detail='删除车辆档案'
    )
    return ok(message='删除成功')
