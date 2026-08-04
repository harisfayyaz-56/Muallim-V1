from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .models import FCMDevice
from .serializers import FCMDeviceSerializer

class FCMDeviceViewSet(viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = FCMDeviceSerializer

    @action(detail=False, methods=['post'], url_path='register')
    def register_device(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token = serializer.validated_data['fcm_token']
        
        # Idempotent registration: link token to current user
        device, created = FCMDevice.objects.update_or_create(
            fcm_token=token,
            defaults={'user': request.user}
        )
        
        return Response(
            {
                'success': True,
                'detail': 'Device registered successfully',
                'created': created
            },
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK
        )

    @action(detail=False, methods=['post'], url_path='unregister')
    def unregister_device(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token = serializer.validated_data['fcm_token']
        
        deleted_count, _ = FCMDevice.objects.filter(fcm_token=token, user=request.user).delete()
        
        if deleted_count > 0:
            return Response(
                {'success': True, 'detail': 'Device unregistered successfully'},
                status=status.HTTP_200_OK
            )
        return Response(
            {'success': False, 'detail': 'Device token not found or not owned by user'},
            status=status.HTTP_404_NOT_FOUND
        )
