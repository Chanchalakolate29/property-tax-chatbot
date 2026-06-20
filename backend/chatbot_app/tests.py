from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.test import APITestCase
from .models import Property, TaxRecord, PaymentHistory, ChatConversation

class PropertyTaxTestCase(APITestCase):
    def setUp(self):
        # Create users
        self.user = User.objects.create_user(
            username='testuser', 
            password='testpassword',
            first_name='Test',
            last_name='User'
        )
        
        # Create a sample property
        self.property = Property.objects.create(
            property_id='PROP999',
            owner_name='Jane Doe',
            address='999 Spruce Rd',
            property_type='Residential',
            zone='Zone A',
            area_sqft=1200.00,
            construction_year=2020,
            annual_rental_value=15000.00,
            owner_user=self.user
        )
        
        # Create tax record
        self.tax_record = TaxRecord.objects.create(
            property=self.property,
            year=2026,
            tax_amount=2160.00,
            due_amount=2160.00,
            status='Unpaid',
            due_date='2026-10-31'
        )

    def test_user_registration(self):
        url = reverse('register')
        data = {
            'username': 'newuser',
            'password': 'newpassword',
            'email': 'newuser@example.com',
            'first_name': 'New',
            'last_name': 'User'
        }
        response = self.client.post(url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn('token', response.data)
        self.assertEqual(response.data['user']['username'], 'newuser')

    def test_user_login(self):
        url = reverse('login')
        data = {
            'username': 'testuser',
            'password': 'testpassword'
        }
        response = self.client.post(url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('token', response.data)

    def test_property_search(self):
        url = reverse('property-search')
        # Search by property ID
        response = self.client.get(url, {'q': 'PROP999'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['owner_name'], 'Jane Doe')
        
        # Search by owner name
        response = self.client.get(url, {'q': 'Jane'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data[0]['property_id'], 'PROP999')

    def test_tax_calculation(self):
        url = reverse('calculate-tax')
        data = {
            'area_sqft': 1500,
            'property_type': 'Commercial',
            'zone': 'Zone B',
            'construction_year': 2010
        }
        # Commercial multiplier = 1.8
        # Zone B base rate = 1.50
        # Year 2010 age = 16 (built 2010, tested 2026), age factor = 0.8 (since age > 15)
        # Expected: 1500 * 1.50 * 1.8 * 0.8 = 3240.00
        response = self.client.post(url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(float(response.data['estimated_tax']), 3240.00)

    def test_payment_simulation(self):
        url = reverse('payments-pay')
        data = {
            'tax_record_id': self.tax_record.id,
            'payment_method': 'Credit Card',
            'amount_paid': 2160.00
        }
        response = self.client.post(url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(float(response.data['remaining_due']), 0.0)
        self.assertEqual(response.data['status'], 'Paid')
        
        # Verify PaymentHistory is created
        self.assertTrue(PaymentHistory.objects.filter(tax_record=self.tax_record).exists())

    def test_chatbot_fallback_interaction(self):
        url = reverse('chatbot-chat')
        data = {
            'message': 'Check status of property PROP999',
            'session_id': 'test-session-123'
        }
        response = self.client.post(url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('response', response.data)
        # Verify property information is in response
        self.assertIn('PROP999', response.data['response'])
        self.assertIn('Jane Doe', response.data['response'])
        self.assertIn('outstanding property tax payments due', response.data['response'])

    def test_payment_trends(self):
        # Authenticate client
        self.client.force_authenticate(user=self.user)
        
        # Simulate payment to create a history log
        pay_url = reverse('payments-pay')
        pay_data = {
            'tax_record_id': self.tax_record.id,
            'payment_method': 'UPI',
            'amount_paid': 1000.00
        }
        self.client.post(pay_url, pay_data, format='json')
        
        # Query trends endpoint
        trends_url = reverse('payment-trends')
        response = self.client.get(trends_url, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(float(response.data[0]['amount_paid']), 1000.00)

    def test_download_receipt(self):
        # Create payment history first
        payment = PaymentHistory.objects.create(
            property=self.property,
            tax_record=self.tax_record,
            amount_paid=2160.00,
            transaction_id='TXN-TEST-1234',
            payment_method='Credit Card',
            status='Success'
        )
        
        # Query download endpoint
        url = reverse('receipt-download', kwargs={'transaction_id': 'TXN-TEST-1234'})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response['Content-Type'], 'text/plain')
        self.assertIn('attachment', response['Content-Disposition'])
        self.assertIn('TXN-TEST-1234', response.content.decode())
