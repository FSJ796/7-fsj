"""视图公共装饰器与权限辅助。"""
from functools import wraps

from django.http import JsonResponse
from django.shortcuts import redirect


def is_admin(user):
    """管理员：超级用户或 staff。"""
    return bool(user.is_authenticated and (user.is_superuser or user.is_staff))


def ajax_login_required(view_func):
    """Ajax 接口登录校验：未登录返回 status=false 并提示前端跳转。"""

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({
                'status': False,
                'data': {'login_required': True},
                'error': '登录已失效，请重新登录',
                'errors': {},
            })
        return view_func(request, *args, **kwargs)

    return wrapper


def admin_required(view_func):
    """仅管理员可访问；Ajax 接口返回 JSON，页面请求跳回看板。"""

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('/login/?next=%s' % request.path)
        if not is_admin(request.user):
            if request.path.startswith('/api/'):
                return JsonResponse({
                    'status': False,
                    'data': {},
                    'error': '该功能仅管理员可操作',
                    'errors': {},
                })
            from django.contrib import messages

            messages.warning(request, '该功能仅管理员可操作')
            return redirect('/dashboard/')
        return view_func(request, *args, **kwargs)

    return wrapper
