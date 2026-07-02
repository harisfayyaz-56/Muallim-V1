from django.http import JsonResponse
from django.db import connection

from users.views import UserProfileViewSet, TeacherViewSet, TeacherPagination
from bookings.views import BookingViewSet
from chat.views import ChatViewSet

def health_check(request):
    try:
        connection.ensure_connection()
        db_status = "connected"
    except Exception as e:
        db_status = f"error: {str(e)}"

    return JsonResponse({
        "status": "ok",
        "database": db_status,
    })
