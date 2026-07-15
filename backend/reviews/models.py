from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator


class Review(models.Model):
    """Student reviews for teachers"""
    booking = models.OneToOneField('bookings.Booking', on_delete=models.CASCADE, related_name='review')
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reviews_given')
    teacher = models.ForeignKey('users.Teacher', on_delete=models.CASCADE, related_name='reviews')
    rating = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    title = models.CharField(max_length=255)
    comment = models.TextField()
    teaching_quality = models.IntegerField(default=5, validators=[MinValueValidator(1), MaxValueValidator(5)])
    communication = models.IntegerField(default=5, validators=[MinValueValidator(1), MaxValueValidator(5)])
    punctuality = models.IntegerField(default=5, validators=[MinValueValidator(1), MaxValueValidator(5)])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        teacher = self.teacher
        reviews = teacher.reviews.all()
        teacher.total_reviews = reviews.count()
        if teacher.total_reviews > 0:
            total_rating = sum(r.rating for r in reviews)
            teacher.rating = round(total_rating / teacher.total_reviews, 2)
        else:
            teacher.rating = 0.0
        teacher.save()

    def delete(self, *args, **kwargs):
        teacher = self.teacher
        super().delete(*args, **kwargs)
        reviews = teacher.reviews.all()
        teacher.total_reviews = reviews.count()
        if teacher.total_reviews > 0:
            total_rating = sum(r.rating for r in reviews)
            teacher.rating = round(total_rating / teacher.total_reviews, 2)
        else:
            teacher.rating = 0.0
        teacher.save()

    def __str__(self):
        return f"Review by {self.student.username} for {self.teacher.user.username}"

    class Meta:
        verbose_name = "Review"
        verbose_name_plural = "Reviews"
        unique_together = ('booking', 'student', 'teacher')
