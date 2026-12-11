"""统一 Ajax 返回结构：{"status": bool, "data": ..., "error": ..., "errors": {...}}"""
from django.http import JsonResponse


def ok(data=None, message=''):
    return JsonResponse({'status': True, 'data': data if data is not None else {}, 'error': None})


def fail(error='操作失败', errors=None, data=None):
    payload = {
        'status': False,
        'data': data if data is not None else {},
        'error': error,
        'errors': errors or {},
    }
    return JsonResponse(payload)
