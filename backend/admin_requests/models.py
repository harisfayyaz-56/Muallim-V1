from django.db import models
from django.contrib.auth.models import User


class AdminRequest(models.Model):
    """Teacher verification and feature requests"""
    REQUEST_TYPE_CHOICES = (
        ('teacher_verification', 'Teacher Verification'),
        ('feature_request', 'Feature Request'),
        ('report', 'Report'),
    )

    REQUEST_STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    )

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='admin_requests')
    request_type = models.CharField(max_length=30, choices=REQUEST_TYPE_CHOICES)
    title = models.CharField(max_length=255)
    description = models.TextField()
    status = models.CharField(max_length=20, choices=REQUEST_STATUS_CHOICES, default='pending')
    admin_notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(blank=True, null=True)

    def __str__(self):
        return f"{self.request_type}: {self.title} - {self.status}"

    class Meta:
        verbose_name = "Admin Request"
        verbose_name_plural = "Admin Requests"
        ordering = ['-created_at']
