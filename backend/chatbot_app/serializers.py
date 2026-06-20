from rest_framework import serializers
from django.contrib.auth.models import User
from .models import Property, TaxRecord, PaymentHistory, ChatConversation, ChatMessage

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'first_name', 'last_name')


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ('username', 'email', 'password', 'first_name', 'last_name')

    def create(self, validated_data):
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data.get('email', ''),
            password=validated_data['password'],
            first_name=validated_data.get('first_name', ''),
            last_name=validated_data.get('last_name', '')
        )
        return user


class TaxRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = TaxRecord
        fields = '__all__'


class PaymentHistorySerializer(serializers.ModelSerializer):
    property_id = serializers.CharField(source='property.property_id', read_only=True)
    class Meta:
        model = PaymentHistory
        fields = '__all__'


class PropertySerializer(serializers.ModelSerializer):
    tax_records = TaxRecordSerializer(many=True, read_only=True)
    payments = PaymentHistorySerializer(many=True, read_only=True)

    class Meta:
        model = Property
        fields = '__all__'


class ChatMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatMessage
        fields = ('id', 'sender', 'message', 'timestamp')


class ChatConversationSerializer(serializers.ModelSerializer):
    messages = ChatMessageSerializer(many=True, read_only=True)

    class Meta:
        model = ChatConversation
        fields = ('id', 'user', 'session_id', 'created_at', 'messages')
