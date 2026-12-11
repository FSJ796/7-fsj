"""系统配置：计费规则与车场信息（仅管理员）。"""
from django.shortcuts import render
from django.views.decorators.http import require_POST

from core.decorators import admin_required, ajax_login_required
from core.forms import BillingRuleForm, ParkingLotForm
from core.models import BillingRule, OperationLog, ParkingLot
from core.utils.response import fail, ok


@admin_required
def config_page(request):
    rule = BillingRule.get_active() or BillingRule.objects.create()
    lot = ParkingLot.get_default()
    if lot is None:
        lot = ParkingLot.objects.create(name='校园智慧停车场', total_spaces=100, address='')
    return render(request, 'config.html', {
        'rule': rule,
        'lot': lot,
        'rule_form': BillingRuleForm(instance=rule),
        'lot_form': ParkingLotForm(instance=lot),
    })


@ajax_login_required
@admin_required
@require_POST
def rule_save(request):
    rule = BillingRule.get_active() or BillingRule.objects.create()
    form = BillingRuleForm(request.POST, instance=rule)
    if not form.is_valid():
        return fail('表单校验未通过',
                    {k: [str(m) for m in v] for k, v in form.errors.items()})
    rule = form.save()
    OperationLog.objects.create(
        operator=request.user, action='修改计费规则', target=rule.name,
        detail='免费%d分钟，首小时%s元，后续%s元/小时，封顶%s元' % (
            rule.free_minutes, rule.first_hour_price, rule.extra_hour_price, rule.daily_cap),
    )
    return ok(message='计费规则已保存')


@ajax_login_required
@admin_required
@require_POST
def lot_save(request):
    lot = ParkingLot.get_default()
    form = ParkingLotForm(request.POST, instance=lot)
    if not form.is_valid():
        return fail('表单校验未通过',
                    {k: [str(m) for m in v] for k, v in form.errors.items()})
    lot = form.save()
    OperationLog.objects.create(
        operator=request.user, action='修改车场信息', target=lot.name,
        detail='总车位 %d，地址 %s' % (lot.total_spaces, lot.address),
    )
    return ok(message='车场信息已保存')
