import uuid
import datetime
from decimal import Decimal
from django.shortcuts import render
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Q
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions
from rest_framework.authtoken.models import Token
from rest_framework.throttling import UserRateThrottle, AnonRateThrottle

class ChatbotUserThrottle(UserRateThrottle):
    rate = '60/minute'

class ChatbotAnonThrottle(AnonRateThrottle):
    rate = '15/minute'

from .models import Property, TaxRecord, PaymentHistory, ChatConversation, ChatMessage
from .serializers import (
    UserSerializer, RegisterSerializer, PropertySerializer, 
    TaxRecordSerializer, PaymentHistorySerializer, ChatMessageSerializer
)
from .services import ChatbotService, calculate_estimated_tax

from django.views.decorators.csrf import ensure_csrf_cookie

# Dashboard Home View
@ensure_csrf_cookie
def index_view(request):
    return render(request, 'index.html')


# Auth View 1: Register User
class RegisterView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            token, _ = Token.objects.get_or_create(user=user)
            return Response({
                'token': token.key,
                'user': UserSerializer(user).data,
                'message': 'Registration successful!'
            }, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# Auth View 2: Login User
class LoginView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')
        
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            token, _ = Token.objects.get_or_create(user=user)
            return Response({
                'token': token.key,
                'user': UserSerializer(user).data,
                'message': 'Login successful!'
            }, status=status.HTTP_200_OK)
        return Response({'error': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)


# Auth View 3: Logout User
class LogoutView(APIView):
    def post(self, request):
        logout(request)
        return Response({'message': 'Logged out successfully!'}, status=status.HTTP_200_OK)


# Auth View 4: Profile & Owned Properties
class UserProfileView(APIView):
    def get(self, request):
        user = request.user
        properties = Property.objects.filter(owner_user=user)
        serializer = PropertySerializer(properties, many=True)
        return Response({
            'user': UserSerializer(user).data,
            'properties': serializer.data
        })


# Property View 1: Search Property
class PropertySearchView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        query = request.query_params.get('q', '')
        if not query:
            return Response({'error': 'Search query is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        # Search by property_id, owner_name, or partial address (limited to top 50 to prevent overload)
        properties = Property.objects.filter(
            Q(property_id__icontains=query) |
            Q(owner_name__icontains=query) |
            Q(address__icontains=query)
        )[:50]
        serializer = PropertySerializer(properties, many=True)
        return Response(serializer.data)


# Property View 2: Tax Records
class PropertyTaxRecordsView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, property_id):
        try:
            prop = Property.objects.get(property_id=property_id.upper())
            records = prop.tax_records.all()
            serializer = TaxRecordSerializer(records, many=True)
            return Response(serializer.data)
        except Property.DoesNotExist:
            return Response({'error': 'Property not found'}, status=status.HTTP_404_NOT_FOUND)


# Property View 3: Payment History
class PropertyPaymentHistoryView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, property_id):
        try:
            prop = Property.objects.get(property_id=property_id.upper())
            payments = prop.payments.all()
            serializer = PaymentHistorySerializer(payments, many=True)
            return Response(serializer.data)
        except Property.DoesNotExist:
            return Response({'error': 'Property not found'}, status=status.HTTP_404_NOT_FOUND)


# Calculator View: Tax Calculation Assistance
class TaxCalculationView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        area_sqft = request.data.get('area_sqft')
        property_type = request.data.get('property_type')
        zone = request.data.get('zone')
        construction_year = request.data.get('construction_year')

        if not all([area_sqft, property_type, zone, construction_year]):
            return Response({'error': 'Missing calculation fields'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            area = float(area_sqft)
            year = int(construction_year)
            estimated_tax = calculate_estimated_tax(area, property_type, zone, year)
            return Response({
                'area_sqft': area,
                'property_type': property_type,
                'zone': zone,
                'construction_year': year,
                'estimated_tax': estimated_tax
            })
        except ValueError:
            return Response({'error': 'Invalid data format'}, status=status.HTTP_400_BAD_REQUEST)


# Payment Simulator View
class PaymentSimulationView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        tax_record_id = request.data.get('tax_record_id')
        payment_method = request.data.get('payment_method', 'Credit Card')
        amount_paid = request.data.get('amount_paid')

        if not tax_record_id:
            return Response({'error': 'Tax record ID is required'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            with transaction.atomic():
                tax_record = TaxRecord.objects.select_for_update().get(id=tax_record_id)
                prop = tax_record.property

                # Determine payment amount using Decimal for precision
                pay_val = Decimal(str(amount_paid)) if amount_paid else tax_record.due_amount
                
                if pay_val <= 0 or pay_val > tax_record.due_amount:
                    return Response({'error': 'Invalid payment amount'}, status=status.HTTP_400_BAD_REQUEST)

                # Process transaction details
                txn_id = f"TXN-{uuid.uuid4().hex[:12].upper()}"
                
                payment = PaymentHistory.objects.create(
                    property=prop,
                    tax_record=tax_record,
                    amount_paid=pay_val,
                    transaction_id=txn_id,
                    payment_method=payment_method,
                    status='Success'
                )

                # Update tax record due balances
                tax_record.due_amount = tax_record.due_amount - pay_val
                if tax_record.due_amount == 0:
                    tax_record.status = 'Paid'
                else:
                    tax_record.status = 'Partially Paid'
                tax_record.save()

                return Response({
                    'message': 'Payment processed successfully',
                    'transaction': PaymentHistorySerializer(payment).data,
                    'remaining_due': tax_record.due_amount,
                    'status': tax_record.status
                }, status=status.HTTP_200_OK)

        except TaxRecord.DoesNotExist:
            return Response({'error': 'Tax record not found'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# Chatbot View
class ChatbotView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ChatbotAnonThrottle, ChatbotUserThrottle]

    def post(self, request):
        message_text = request.data.get('message', '').strip()
        session_id = request.data.get('session_id')
        lang = request.data.get('lang', 'en')
        state = request.data.get('state', {})

        if not message_text:
            return Response({'error': 'Message is required'}, status=status.HTTP_400_BAD_REQUEST)

        # Retrieve or create conversation
        if request.user.is_authenticated:
            conversation, _ = ChatConversation.objects.get_or_create(
                user=request.user
            )
        else:
            if not session_id:
                session_id = str(uuid.uuid4())
            conversation, _ = ChatConversation.objects.get_or_create(
                session_id=session_id
            )

        if message_text == '__load_history__':
            messages = conversation.messages.all()
            history = ChatMessageSerializer(messages, many=True).data
            return Response({
                'session_id': session_id,
                'response': '',
                'history': history
            })

        # Generate response using ChatbotService
        bot_response, updated_state = ChatbotService.get_chatbot_response(conversation, message_text, lang=lang, state=state)
        
        # Prune guest conversation messages to keep last 50
        if not request.user.is_authenticated:
            msg_count = conversation.messages.count()
            if msg_count > 50:
                old_messages = conversation.messages.order_by('timestamp')[:msg_count - 50]
                ChatMessage.objects.filter(id__in=[m.id for m in old_messages]).delete()
        
        # Load all history for this conversation
        messages = conversation.messages.all()
        history = ChatMessageSerializer(messages, many=True).data

        return Response({
            'session_id': session_id,
            'response': bot_response,
            'history': history,
            'state': updated_state
        })


from django.http import HttpResponse

# Analytics view for user property payment trends
class PaymentTrendsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        properties = Property.objects.filter(owner_user=request.user)
        payments = PaymentHistory.objects.filter(property__in=properties).order_by('payment_date')
        serializer = PaymentHistorySerializer(payments, many=True)
        return Response(serializer.data)


# Backend receipt download stream
class DownloadReceiptView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, transaction_id):
        try:
            payment = PaymentHistory.objects.get(transaction_id=transaction_id.upper())
            prop = payment.property
            
            receipt_text = f"""
==================================================
        TAXEASE AI — MUNICIPAL CLEARANCE
==================================================
TRANSACTION RECEIPT

Transaction ID:     {payment.transaction_id}
Property Code:      {prop.property_id}
Owner Name:         {prop.owner_name}
Property Address:   {prop.address}
Property Category:  {prop.property_type}
Location Zone:      {prop.zone}

Tax Assessment:     Financial Year {payment.tax_record.year}
Amount Transacted:  ₹{float(payment.amount_paid):,.2f} INR
Payment Method:     {payment.payment_method}
Payment Date:       {payment.payment_date.strftime('%Y-%m-%d %H:%M:%S')}
Status:             {payment.status.upper()}

==================================================
Thank you for your secure municipal clearance.
This is an official transaction document.
==================================================
"""
            response = HttpResponse(receipt_text.strip(), content_type='text/plain')
            response['Content-Disposition'] = f'attachment; filename="TaxEase_Receipt_{payment.transaction_id}.txt"'
            return response
            
        except PaymentHistory.DoesNotExist:
            return Response({'error': 'Transaction receipt not found'}, status=status.HTTP_404_NOT_FOUND)
