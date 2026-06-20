import os
import django
import datetime

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'property_tax_project.settings')
django.setup()

from django.contrib.auth.models import User
from chatbot_app.models import Property, TaxRecord, PaymentHistory

def seed_database():
    print("Starting database seeding...")

    # Clear existing data to avoid duplicates and outdated years
    print("Clearing existing database records...")
    PaymentHistory.objects.all().delete()
    TaxRecord.objects.all().delete()
    Property.objects.all().delete()

    # 1. Create superuser and normal user
    admin_username = 'admin'
    admin_password = 'admin123'
    if not User.objects.filter(username=admin_username).exists():
        print(f"Creating superuser: {admin_username}")
        User.objects.create_superuser(
            username=admin_username,
            email='admin@taxease.gov',
            password=admin_password,
            first_name='Admin',
            last_name='User'
        )
    else:
        print(f"Superuser {admin_username} already exists.")

    test_username = 'johndoe'
    test_password = 'password123'
    if not User.objects.filter(username=test_username).exists():
        print(f"Creating test user: {test_username}")
        john_user = User.objects.create_user(
            username=test_username,
            email='john.doe@example.com',
            password=test_password,
            first_name='John',
            last_name='Doe'
        )
    else:
        john_user = User.objects.get(username=test_username)
        print(f"Test user {test_username} already exists.")

    # 2. Add properties
    properties_data = [
        {
            'property_id': 'PROP001',
            'owner_name': 'John Doe',
            'address': '123 Maple Street, Ward 5, Downtown',
            'property_type': 'Residential',
            'zone': 'Zone A',
            'area_sqft': 1500.00,
            'construction_year': 2018,
            'annual_rental_value': 18000.00,
            'owner_user': john_user
        },
        {
            'property_id': 'PROP002',
            'owner_name': 'Sarah Jenkins',
            'address': '456 Oak Avenue, Commerce District',
            'property_type': 'Commercial',
            'zone': 'Zone B',
            'area_sqft': 2400.00,
            'construction_year': 2012,
            'annual_rental_value': 45000.00,
            'owner_user': None
        },
        {
            'property_id': 'PROP003',
            'owner_name': 'David Chen',
            'address': '789 Industrial Parkway, Sector 4',
            'property_type': 'Industrial',
            'zone': 'Zone C',
            'area_sqft': 5000.00,
            'construction_year': 2005,
            'annual_rental_value': 90000.00,
            'owner_user': None
        },
        {
            'property_id': 'PROP004',
            'owner_name': 'Alice Cooper',
            'address': '321 Birch Lane, Quiet Suburbs',
            'property_type': 'Residential',
            'zone': 'Zone C',
            'area_sqft': 950.00,
            'construction_year': 2022,
            'annual_rental_value': 12000.00,
            'owner_user': None
        }
    ]

    properties = {}
    for p_data in properties_data:
        prop, created = Property.objects.get_or_create(
            property_id=p_data['property_id'],
            defaults=p_data
        )
        properties[p_data['property_id']] = prop
        if created:
            print(f"Created property: {prop.property_id}")
        else:
            print(f"Property {prop.property_id} already exists.")

    # 3. Add tax records and payments
    # PROP001: 2025 (Paid), 2026 (Unpaid)
    p1 = properties['PROP001']
    r1_2025, created = TaxRecord.objects.get_or_create(
        property=p1, year=2025,
        defaults={
            'tax_amount': 2700.00,
            'due_amount': 0.00,
            'status': 'Paid',
            'due_date': datetime.date(2025, 10, 31)
        }
    )
    if created:
        print("Created Tax Record: PROP001 - 2025")
        PaymentHistory.objects.create(
            property=p1, tax_record=r1_2025,
            amount_paid=2700.00,
            transaction_id='TXN-PROP1-2025',
            payment_method='Net Banking',
            status='Success'
        )

    r1_2026, created = TaxRecord.objects.get_or_create(
        property=p1, year=2026,
        defaults={
            'tax_amount': 2700.00,
            'due_amount': 2700.00,
            'status': 'Unpaid',
            'due_date': datetime.date(2026, 10, 31)
        }
    )
    if created:
        print("Created Tax Record: PROP001 - 2026")

    # PROP002: 2025 (Paid), 2026 (Partially Paid)
    p2 = properties['PROP002']
    r2_2025, created = TaxRecord.objects.get_or_create(
        property=p2, year=2025,
        defaults={
            'tax_amount': 5832.00,
            'due_amount': 0.00,
            'status': 'Paid',
            'due_date': datetime.date(2025, 10, 31)
        }
    )
    if created:
        print("Created Tax Record: PROP002 - 2025")
        PaymentHistory.objects.create(
            property=p2, tax_record=r2_2025,
            amount_paid=5832.00,
            transaction_id='TXN-PROP2-2025',
            payment_method='Credit Card',
            status='Success'
        )

    r2_2026, created = TaxRecord.objects.get_or_create(
        property=p2, year=2026,
        defaults={
            'tax_amount': 5832.00,
            'due_amount': 2000.00,
            'status': 'Partially Paid',
            'due_date': datetime.date(2026, 10, 31)
        }
    )
    if created:
        print("Created Tax Record: PROP002 - 2026")
        PaymentHistory.objects.create(
            property=p2, tax_record=r2_2026,
            amount_paid=3832.00,
            transaction_id='TXN-PROP2-2026-PART',
            payment_method='UPI',
            status='Success'
        )

    # PROP003: 2025 (Paid), 2026 (Unpaid)
    p3 = properties['PROP003']
    r3_2025, created = TaxRecord.objects.get_or_create(
        property=p3, year=2025,
        defaults={
            'tax_amount': 8800.00,
            'due_amount': 0.00,
            'status': 'Paid',
            'due_date': datetime.date(2025, 10, 31)
        }
    )
    if created:
        print("Created Tax Record: PROP003 - 2025")
        PaymentHistory.objects.create(
            property=p3, tax_record=r3_2025,
            amount_paid=8800.00,
            transaction_id='TXN-PROP3-2025',
            payment_method='Net Banking',
            status='Success'
        )

    r3_2026, created = TaxRecord.objects.get_or_create(
        property=p3, year=2026,
        defaults={
            'tax_amount': 8800.00,
            'due_amount': 8800.00,
            'status': 'Unpaid',
            'due_date': datetime.date(2026, 10, 31)
        }
    )
    if created:
        print("Created Tax Record: PROP003 - 2026")

    # PROP004: 2025 (Paid), 2026 (Paid)
    p4 = properties['PROP004']
    r4_2025, created = TaxRecord.objects.get_or_create(
        property=p4, year=2025,
        defaults={
            'tax_amount': 950.00,
            'due_amount': 0.00,
            'status': 'Paid',
            'due_date': datetime.date(2025, 10, 31)
        }
    )
    if created:
        print("Created Tax Record: PROP004 - 2025")
        PaymentHistory.objects.create(
            property=p4, tax_record=r4_2025,
            amount_paid=950.00,
            transaction_id='TXN-PROP4-2025',
            payment_method='UPI',
            status='Success'
        )

    r4_2026, created = TaxRecord.objects.get_or_create(
        property=p4, year=2026,
        defaults={
            'tax_amount': 950.00,
            'due_amount': 0.00,
            'status': 'Paid',
            'due_date': datetime.date(2026, 10, 31)
        }
    )
    if created:
        print("Created Tax Record: PROP004 - 2026")
        PaymentHistory.objects.create(
            property=p4, tax_record=r4_2026,
            amount_paid=950.00,
            transaction_id='TXN-PROP4-2026',
            payment_method='Credit Card',
            status='Success'
        )

    print("Database seeding completed successfully!")

if __name__ == '__main__':
    seed_database()
