from django.contrib import admin
from .models import Property, TaxRecord, PaymentHistory, ChatConversation, ChatMessage


@admin.register(Property)
class PropertyAdmin(admin.ModelAdmin):
    list_display = ('property_id', 'owner_name', 'property_type', 'zone', 'area_sqft', 'construction_year')
    search_fields = ('property_id', 'owner_name', 'address')
    list_filter = ('property_type', 'zone')
    ordering = ('property_id',)


@admin.register(TaxRecord)
class TaxRecordAdmin(admin.ModelAdmin):
    list_display = ('property', 'year', 'tax_amount', 'due_amount', 'status', 'due_date')
    list_filter = ('status', 'year')
    search_fields = ('property__property_id', 'property__owner_name')
    ordering = ('-year',)


@admin.register(PaymentHistory)
class PaymentHistoryAdmin(admin.ModelAdmin):
    list_display = ('transaction_id', 'property', 'amount_paid', 'payment_method', 'status', 'payment_date')
    list_filter = ('status', 'payment_method')
    search_fields = ('transaction_id', 'property__property_id')
    ordering = ('-payment_date',)


@admin.register(ChatConversation)
class ChatConversationAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'session_id', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('user__username', 'session_id')


@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = ('id', 'conversation', 'sender', 'short_message', 'timestamp')
    list_filter = ('sender', 'timestamp')
    search_fields = ('message',)
    ordering = ('-timestamp',)

    def short_message(self, obj):
        return obj.message[:80] + '...' if len(obj.message) > 80 else obj.message
    short_message.short_description = 'Message'
