"""模板全局上下文：导航与车场信息。"""
from core.decorators import is_admin


def parking_info(request):
    from core.models import ParkingLot

    lot = ParkingLot.get_default()
    return {
        'parking_lot': lot,
        'is_admin_user': is_admin(request.user),
    }
