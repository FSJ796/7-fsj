from django.contrib import admin

from core.models import (
    Anomaly,
    BillingRule,
    MonthlyCard,
    OperationLog,
    ParkingLot,
    ParkingRecord,
    Vehicle,
)


@admin.register(Vehicle)
class VehicleAdmin(admin.ModelAdmin):
    list_display = ('plate_no', 'owner', 'phone', 'car_type', 'status', 'created_at')
    search_fields = ('plate_no', 'owner', 'phone')
    list_filter = ('car_type', 'status')


@admin.register(MonthlyCard)
class MonthlyCardAdmin(admin.ModelAdmin):
    list_display = ('vehicle', 'start_date', 'end_date', 'amount', 'status')
    search_fields = ('vehicle__plate_no',)
    list_filter = ('status',)


@admin.register(ParkingRecord)
class ParkingRecordAdmin(admin.ModelAdmin):
    list_display = ('plate_no', 'entry_time', 'exit_time', 'duration_minutes',
                    'amount', 'status', 'source', 'operator')
    search_fields = ('plate_no',)
    list_filter = ('status', 'source')


@admin.register(BillingRule)
class BillingRuleAdmin(admin.ModelAdmin):
    list_display = ('name', 'free_minutes', 'unit_minutes', 'first_hour_price',
                    'extra_hour_price', 'daily_cap', 'is_active')
    list_filter = ('is_active',)


@admin.register(ParkingLot)
class ParkingLotAdmin(admin.ModelAdmin):
    list_display = ('name', 'total_spaces', 'address', 'created_at')


@admin.register(Anomaly)
class AnomalyAdmin(admin.ModelAdmin):
    list_display = ('plate_no', 'anomaly_type', 'status', 'handler', 'handled_at', 'created_at')
    search_fields = ('plate_no',)
    list_filter = ('anomaly_type', 'status')


@admin.register(OperationLog)
class OperationLogAdmin(admin.ModelAdmin):
    list_display = ('operator', 'action', 'target', 'created_at')
    search_fields = ('action', 'target')
    list_filter = ('action',)
