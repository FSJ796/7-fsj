from django.urls import path

from core.views import anomalies, auth, cards, config, dashboard, parking, records, vehicles

urlpatterns = [
    # 认证
    path('login/', auth.login_view, name='login'),
    path('logout/', auth.logout_view, name='logout'),
    path('captcha/', auth.captcha_view, name='captcha'),

    # 看板
    path('', dashboard.dashboard, name='home'),
    path('dashboard/', dashboard.dashboard, name='dashboard'),
    path('api/dashboard/', dashboard.dashboard_data, name='dashboard_data'),

    # 车辆档案
    path('vehicles/', vehicles.vehicle_list, name='vehicle_list'),
    path('vehicles/table/', vehicles.vehicle_table, name='vehicle_table'),
    path('api/vehicles/<int:pk>/', vehicles.vehicle_detail, name='vehicle_detail'),
    path('api/vehicles/save/', vehicles.vehicle_save, name='vehicle_save'),
    path('api/vehicles/delete/', vehicles.vehicle_delete, name='vehicle_delete'),

    # 月卡
    path('cards/', cards.card_list, name='card_list'),
    path('cards/table/', cards.card_table, name='card_table'),
    path('api/cards/<int:pk>/', cards.card_detail, name='card_detail'),
    path('api/cards/save/', cards.card_save, name='card_save'),
    path('api/cards/delete/', cards.card_delete, name='card_delete'),
    path('api/cards/import/', cards.card_import, name='card_import'),

    # 进出场
    path('parking/entry/', parking.entry_page, name='entry_page'),
    path('parking/exit/', parking.exit_page, name='exit_page'),
    path('api/parking/entry/', parking.api_entry, name='api_entry'),
    path('api/parking/exit/', parking.api_exit, name='api_exit'),

    # 停车记录
    path('records/', records.record_list, name='record_list'),
    path('records/export/', records.record_export, name='record_export'),
    path('records/<int:pk>/detail/', records.record_detail, name='record_detail'),

    # 异常台账
    path('anomalies/', anomalies.anomaly_list, name='anomaly_list'),
    path('api/anomalies/handle/', anomalies.anomaly_handle, name='anomaly_handle'),

    # 系统配置
    path('config/', config.config_page, name='config_page'),
    path('api/config/rule/', config.rule_save, name='rule_save'),
    path('api/config/lot/', config.lot_save, name='lot_save'),
]
