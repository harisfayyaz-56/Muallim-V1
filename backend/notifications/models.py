from django.db import models
from django.contrib.auth.models import User

class FCMDevice(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='fcm_devices')
    fcm_token = models.TextField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username} - {self.fcm_token[:20]}..."

    class Meta:
        db_table = 'fcm_devices'
        verbose_name = 'FCM Device'
        verbose_name_plural = 'FCM Devices'
