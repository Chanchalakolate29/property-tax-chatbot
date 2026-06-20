from django.urls import path
from .views import (
    index_view, RegisterView, LoginView, LogoutView, UserProfileView,
    PropertySearchView, PropertyTaxRecordsView, PropertyPaymentHistoryView,
    TaxCalculationView, PaymentSimulationView, ChatbotView,
    PaymentTrendsView, DownloadReceiptView
)

urlpatterns = [
    path('', index_view, name='index'),
    path('api/auth/register/', RegisterView.as_view(), name='register'),
    path('api/auth/login/', LoginView.as_view(), name='login'),
    path('api/auth/logout/', LogoutView.as_view(), name='logout'),
    path('api/auth/profile/', UserProfileView.as_view(), name='profile'),
    path('api/properties/', PropertySearchView.as_view(), name='property-search'),
    path('api/properties/<str:property_id>/tax-records/', PropertyTaxRecordsView.as_view(), name='property-tax-records'),
    path('api/properties/<str:property_id>/payment-history/', PropertyPaymentHistoryView.as_view(), name='property-payment-history'),
    path('api/properties/calculate-tax/', TaxCalculationView.as_view(), name='calculate-tax'),
    path('api/payments/pay/', PaymentSimulationView.as_view(), name='payments-pay'),
    path('api/payments/trends/', PaymentTrendsView.as_view(), name='payment-trends'),
    path('api/payments/receipt/<str:transaction_id>/download/', DownloadReceiptView.as_view(), name='receipt-download'),
    path('api/chatbot/chat/', ChatbotView.as_view(), name='chatbot-chat'),
]
