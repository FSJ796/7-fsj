"""车辆进场、出场识别与计费结算。"""
import os
import uuid
from decimal import Decimal

from django.conf import settings
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.shortcuts import render
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.http import require_POST

from core.decorators import ajax_login_required
from core.models import (
    Anomaly,
    OperationLog,
    ParkingLot,
    ParkingRecord,
    Vehicle,
)
from core.utils import billing, plate as plate_utils
from core.utils.response import fail, ok

ALLOWED_IMAGE_EXT = ('.jpg', '.jpeg', '.png', '.bmp', '.webp')


def entry_page(request):
    lot = ParkingLot.get_default()
    return render(request, 'parking/scan.html', {
        'mode': 'entry',
        'page_title': '车辆进场',
        'lot': lot,
        'threshold': settings.PARKING['PLATE_CONFIDENCE_THRESHOLD'],
    })


def exit_page(request):
    lot = ParkingLot.get_default()
    return render(request, 'parking/scan.html', {
        'mode': 'exit',
        'page_title': '车辆出场',
        'lot': lot,
        'threshold': settings.PARKING['PLATE_CONFIDENCE_THRESHOLD'],
    })


def _save_temp(upload):
    ext = os.path.splitext(upload.name or '')[1].lower()
    if ext not in ALLOWED_IMAGE_EXT:
        ext = '.jpg'
    return default_storage.save('temp/%s%s' % (uuid.uuid4().hex, ext), upload)


def _image_url(name):
    if not name:
        return ''
    return settings.MEDIA_URL + name


def _attach_image(record, field_name, temp_name):
    """把临时抓拍图落到记录字段上，并删除临时文件。"""
    if not temp_name or not default_storage.exists(temp_name):
        return
    with default_storage.open(temp_name, 'rb') as handle:
        content = handle.read()
    default_storage.delete(temp_name)
    field = getattr(record, field_name)
    field.save(os.path.basename(temp_name), ContentFile(content), save=False)


def _recognize(request):
    """处理抓拍上传与识别，返回 (temp_name, recognize_result)。"""
    temp_name = ''
    upload = request.FILES.get('image')
    if upload:
        temp_name = _save_temp(upload)
    else:
        reuse = (request.POST.get('temp_image') or '').strip()
        if reuse and default_storage.exists(reuse):
            temp_name = reuse

    result = {'success': False, 'plate': '', 'confidence': 0.0, 'box': None,
              'elapsed_ms': 0, 'error': ''}
    if temp_name:
        result = plate_utils.recognize(default_storage.path(temp_name))
    return temp_name, result


def _resolve_plate(manual_plate, recognized):
    plate = manual_plate or recognized
    plate = (plate or '').upper().replace('·', '').replace(' ', '').strip()
    if plate and not 6 <= len(plate) <= 9:
        return ''
    return plate


def _base_data(plate, result, temp_name, source):
    return {
        'plate': plate,
        'confidence': result['confidence'],
        'box': result['box'],
        'elapsed_ms': result['elapsed_ms'],
        'image_url': _image_url(temp_name),
        'temp_image': temp_name,
        'source': source,
        'engine_available': plate_utils.is_available(),
        'threshold': settings.PARKING['PLATE_CONFIDENCE_THRESHOLD'],
    }


def _create_low_confidence_anomaly(record, confidence):
    Anomaly.objects.create(
        record=record, plate_no=record.plate_no, anomaly_type=Anomaly.TYPE_LOW_CONFIDENCE,
        description='识别置信度 %.2f 低于阈值 %.2f，已人工确认' % (
            confidence, settings.PARKING['PLATE_CONFIDENCE_THRESHOLD']),
    )
    record.source = '人工'
    record.save(update_fields=['source', 'updated_at'])


def _fmt(dt):
    if not dt:
        return ''
    return timezone.localtime(dt).strftime('%Y-%m-%d %H:%M:%S')


@ajax_login_required
@require_POST
def api_entry(request):
    now = timezone.now()
    manual_plate = (request.POST.get('plate') or '').strip()
    temp_name, result = _recognize(request)
    if not temp_name and not manual_plate:
        return fail('请先抓拍车辆照片或人工录入车牌')

    plate_no = _resolve_plate(manual_plate, result['plate'])
    source = '人工' if manual_plate else '识别'
    data = _base_data(plate_no, result, temp_name, source)
    if result['error']:
        data['recognize_error'] = result['error']

    if not plate_no:
        data['need_manual'] = True
        return fail(result['error'] or '未识别到车牌，请人工录入车牌', data=data)

    threshold = settings.PARKING['PLATE_CONFIDENCE_THRESHOLD']
    if source == '识别' and result['success'] and result['confidence'] < threshold:
        data['need_confirm'] = True
        return ok(data, '识别置信度较低（%.0f%%），请人工确认车牌' % (result['confidence'] * 100))

    # 同车牌 60 秒内重复请求幂等，不重复建单
    cache_key = 'parking_entry:%s' % plate_no
    cached = cache.get(cache_key)
    if cached:
        cached_data = dict(cached)
        cached_data.update({'plate': plate_no, 'temp_image': '', 'image_url': cached_data.get('image_url', '')})
        if temp_name and default_storage.exists(temp_name):
            default_storage.delete(temp_name)
        return ok(cached_data, '重复请求已忽略（%d 秒幂等窗口）' % settings.PARKING['IDEMPOTENT_SECONDS'])

    open_record = ParkingRecord.objects.filter(
        plate_no=plate_no, status=ParkingRecord.STATUS_IN
    ).order_by('-entry_time').first()
    if open_record:
        Anomaly.objects.create(
            record=open_record, plate_no=plate_no, anomaly_type=Anomaly.TYPE_DUPLICATE,
            description='车辆已于 %s 进场且仍在场，本次记为重复入场' % _fmt(open_record.entry_time),
        )
        data.update({
            'action': 'duplicate',
            'record_id': open_record.pk,
            'entry_time': _fmt(open_record.entry_time),
            'lot_full': False,
        })
        if temp_name and default_storage.exists(temp_name):
            default_storage.delete(temp_name)
        cache.set(cache_key, data, settings.PARKING['IDEMPOTENT_SECONDS'])
        return ok(data, '该车牌已有在场记录，已记录“重复入场”异常')

    lot = ParkingLot.get_default()
    if lot and lot.is_full():
        Anomaly.objects.create(
            plate_no=plate_no, anomaly_type=Anomaly.TYPE_LOT_FULL,
            description='车位已满（%d/%d），拒绝入场' % (lot.occupied_count(), lot.total_spaces),
        )
        data.update({'action': 'lot_full', 'lot_full': True})
        if temp_name and default_storage.exists(temp_name):
            default_storage.delete(temp_name)
        cache.set(cache_key, data, settings.PARKING['IDEMPOTENT_SECONDS'])
        return fail('车位已满，拒绝入场', data=data)

    vehicle = Vehicle.objects.filter(plate_no=plate_no).first()
    record = ParkingRecord(
        plate_no=plate_no,
        vehicle=vehicle,
        lot=lot,
        entry_time=now,
        status=ParkingRecord.STATUS_IN,
        entry_confidence=result['confidence'],
        source=source,
        operator=request.user,
    )
    _attach_image(record, 'entry_image', temp_name)
    record.save()

    if source == '识别' and result['success'] and result['confidence'] < threshold:
        _create_low_confidence_anomaly(record, result['confidence'])

    OperationLog.objects.create(
        operator=request.user, action='车辆进场', target=plate_no,
        detail='来源：%s，置信度 %.2f' % (source, result['confidence']),
    )

    data.update({
        'action': 'entry',
        'record_id': record.pk,
        'entry_time': _fmt(record.entry_time),
        'image_url': record.entry_image.url if record.entry_image else data['image_url'],
        'temp_image': '',
        'lot_full': False,
        'occupied': lot.occupied_count() if lot else 0,
        'total_spaces': lot.total_spaces if lot else 0,
    })
    cache.set(cache_key, data, settings.PARKING['IDEMPOTENT_SECONDS'])
    return ok(data, '进场成功，欢迎光临')


@ajax_login_required
@require_POST
def api_exit(request):
    now = timezone.now()
    manual_plate = (request.POST.get('plate') or '').strip()
    entry_time_raw = (request.POST.get('entry_time') or '').strip()
    temp_name, result = _recognize(request)
    if not temp_name and not manual_plate:
        return fail('请先抓拍车辆照片或人工录入车牌')

    plate_no = _resolve_plate(manual_plate, result['plate'])
    source = '人工' if manual_plate else '识别'
    data = _base_data(plate_no, result, temp_name, source)
    if result['error']:
        data['recognize_error'] = result['error']

    if not plate_no:
        data['need_manual'] = True
        return fail(result['error'] or '未识别到车牌，请人工录入车牌', data=data)

    threshold = settings.PARKING['PLATE_CONFIDENCE_THRESHOLD']
    if source == '识别' and result['success'] and result['confidence'] < threshold:
        data['need_confirm'] = True
        return ok(data, '识别置信度较低（%.0f%%），请人工确认车牌' % (result['confidence'] * 100))

    record = ParkingRecord.objects.filter(
        plate_no=plate_no, status=ParkingRecord.STATUS_IN
    ).order_by('-entry_time').first()

    if record is None and not entry_time_raw:
        Anomaly.objects.create(
            plate_no=plate_no, anomaly_type=Anomaly.TYPE_NO_ENTRY,
            description='出场识别未找到该车牌的入场记录，等待人工补录',
        )
        data.update({'action': 'no_entry', 'need_entry_time': True})
        if temp_name and default_storage.exists(temp_name):
            default_storage.delete(temp_name)
        return ok(data, '未找到入场记录，请人工补录入场时间后结算')

    if record is None:
        entry_time = parse_datetime(entry_time_raw)
        if entry_time is None:
            return fail('入场时间格式不正确', data=data)
        if timezone.is_naive(entry_time):
            entry_time = timezone.make_aware(entry_time)
        if entry_time > now:
            return fail('入场时间不能晚于当前时间', {'entry_time': ['入场时间不能晚于当前时间']}, data=data)
        vehicle = Vehicle.objects.filter(plate_no=plate_no).first()
        record = ParkingRecord(
            plate_no=plate_no, vehicle=vehicle, lot=ParkingLot.get_default(),
            entry_time=entry_time, status=ParkingRecord.STATUS_IN,
            source='人工', operator=request.user,
        )
        record.save()
        OperationLog.objects.create(
            operator=request.user, action='补录入场记录', target=plate_no,
            detail='补录入场时间 %s' % _fmt(entry_time),
        )

    rule = billing.load_rule()
    fee = billing.calculate_fee(record.entry_time, now, rule)

    vehicle = record.vehicle or Vehicle.objects.filter(plate_no=plate_no).first()
    card = vehicle.valid_card(timezone.localdate()) if vehicle else None
    if card:
        status = ParkingRecord.STATUS_MONTHLY
        amount = Decimal('0.00')
        detail = '%s；月卡有效期内（%s ~ %s），免收停车费' % (
            fee['detail'], card.start_date, card.end_date)
    elif fee['amount'] == 0:
        status = ParkingRecord.STATUS_FREE
        amount = Decimal('0.00')
        detail = fee['detail']
    else:
        status = ParkingRecord.STATUS_PAID
        amount = fee['amount']
        detail = fee['detail']

    record.exit_time = now
    record.duration_minutes = fee['duration_minutes']
    record.amount = amount
    record.billing_detail = detail
    record.status = status
    record.exit_confidence = result['confidence']
    record.operator = record.operator or request.user
    _attach_image(record, 'exit_image', temp_name)
    if source == '人工':
        record.source = '人工'
    record.save()

    if source == '识别' and result['success'] and result['confidence'] < threshold:
        _create_low_confidence_anomaly(record, result['confidence'])

    OperationLog.objects.create(
        operator=request.user, action='车辆出场结算', target=plate_no,
        detail='时长 %d 分钟，金额 %s 元，状态 %s' % (fee['duration_minutes'], amount, status),
    )

    data.update({
        'action': 'exit',
        'record_id': record.pk,
        'entry_time': _fmt(record.entry_time),
        'exit_time': _fmt(record.exit_time),
        'duration_minutes': fee['duration_minutes'],
        'duration_text': billing.format_duration(fee['duration_minutes']),
        'amount': '%.2f' % amount,
        'billing_detail': detail,
        'status': status,
        'is_monthly': card is not None,
        'image_url': record.exit_image.url if record.exit_image else data['image_url'],
        'temp_image': '',
    })
    return ok(data, '出场成功，%s停车费 %s 元' % ('月卡' if card else '应收', '%.2f' % amount))
