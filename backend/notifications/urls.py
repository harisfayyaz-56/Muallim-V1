from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import FCMDeviceViewSet

router = DefaultRouter()
router.register(r'devices', FCMDeviceViewSet, basename='devices')

urlpatterns = [
    path('', include(router.urls)),
]
