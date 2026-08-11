from rest_framework import serializers


class FCMDeviceSerializer(serializers.Serializer):
    """
    Simple serializer for FCM token registration/unregistration.
    Uses a plain Serializer (not ModelSerializer) intentionally so that
    the model-level unique constraint on fcm_token does NOT cause 400s
    on re-registration or unregistration requests.
    """
    fcm_token = serializers.CharField(required=True, allow_blank=False)
