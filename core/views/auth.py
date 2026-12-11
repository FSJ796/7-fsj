"""登录、验证码、注销。"""
import time

from django.contrib.auth import authenticate, login, logout
from django.http import HttpResponse
from django.shortcuts import redirect, render

from core.utils import captcha as captcha_util
from core.utils.response import fail, ok

CAPTCHA_SESSION_KEY = captcha_util.CAPTCHA_SESSION_KEY
CAPTCHA_EXPIRE_SECONDS = 300


def login_view(request):
    if request.user.is_authenticated:
        return redirect('/dashboard/')

    if request.method == 'POST':
        username = (request.POST.get('username') or '').strip()
        password = request.POST.get('password') or ''
        code = (request.POST.get('captcha') or '').strip().upper()
        raw_code = request.session.get(CAPTCHA_SESSION_KEY) or {}
        request.session.pop(CAPTCHA_SESSION_KEY, None)  # 验证码一次性使用

        errors = {}
        if not username:
            errors['username'] = ['请输入用户名']
        if not password:
            errors['password'] = ['请输入密码']
        if not code:
            errors['captcha'] = ['请输入验证码']
        elif (not raw_code
              or time.time() - raw_code.get('ts', 0) > CAPTCHA_EXPIRE_SECONDS
              or code != (raw_code.get('code') or '').upper()):
            errors['captcha'] = ['验证码错误或已过期']

        if errors:
            return fail('请检查表单填写', errors)

        user = authenticate(request, username=username, password=password)
        if user is None:
            return fail('用户名或密码错误', {'password': ['用户名或密码错误']})
        if not user.is_active:
            return fail('账号已被禁用，请联系管理员')

        login(request, user)
        next_url = request.POST.get('next') or request.GET.get('next') or '/dashboard/'
        if not next_url.startswith('/'):
            next_url = '/dashboard/'
        return ok({'redirect': next_url})

    return render(request, 'login.html', {'next': request.GET.get('next', '')})


def captcha_view(request):
    code = captcha_util.generate_code()
    request.session[CAPTCHA_SESSION_KEY] = {'code': code, 'ts': time.time()}
    buffer = captcha_util.render_image(code)
    response = HttpResponse(buffer.getvalue(), content_type='image/png')
    response['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    response['Pragma'] = 'no-cache'
    return response


def logout_view(request):
    logout(request)
    return redirect('/login/')
