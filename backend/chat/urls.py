from django.urls import path, include
from rest_framework.routers import DefaultRouter
from chat import views

router = DefaultRouter()
router.register(r'chat/threads', views.ChatViewSet, basename='chat-threads')

urlpatterns = [
    path('', include(router.urls)),
]
