from rest_framework import serializers
from .models import FCMDevice

class FCMDeviceSerializer(serializers.ModelSerializer):
    class Meta:
        model = FCMDevice
        fields = ['fcm_token']
        extra_kwargs = {
            'fcm_token': {'required': True, 'allow_blank': False}
        }
