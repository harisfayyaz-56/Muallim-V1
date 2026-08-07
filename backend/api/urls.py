from django.urls import path, include
from . import views

urlpatterns = [
    path('health/', views.health_check),
    path('', include('users.urls')),
    path('', include('bookings.urls')),
    path('', include('chat.urls')),
    path('', include('reviews.urls')),
    path('notifications/', include('notifications.urls')),
]