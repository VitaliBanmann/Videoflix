from django.db import models
from django.core.validators import FileExtensionValidator


class Genre(models.Model):
    """Genre model for video categorization."""

    name = models.CharField(max_length=50, unique=True)
    description = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']
        verbose_name_plural = 'Genres'

    def __str__(self):
        return self.name


class Video(models.Model):
    """Video model for storing video metadata and references."""

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    genre = models.ForeignKey(
        Genre, on_delete=models.SET_NULL, null=True, related_name='videos'
    )
    thumbnail = models.ImageField(upload_to='thumbnails/')
    original_file = models.FileField(
        upload_to='uploads/',
        validators=[
            FileExtensionValidator(allowed_extensions=['mp4', 'mkv', 'avi', 'mov'])
        ],
    )
    duration = models.IntegerField(
        null=True, blank=True, help_text='Duration in seconds'
    )
    views = models.IntegerField(default=0)
    is_published = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['genre', '-created_at']),
            models.Index(fields=['is_published']),
        ]

    def __str__(self):
        return self.title


class VideoResolution(models.Model):
    """HLS Video resolutions (480p, 720p, 1080p) for streaming."""

    RESOLUTION_CHOICES = (
        ('480p', '480p'),
        ('720p', '720p'),
        ('1080p', '1080p'),
    )

    video = models.ForeignKey(
        Video, on_delete=models.CASCADE, related_name='resolutions'
    )
    resolution = models.CharField(max_length=10, choices=RESOLUTION_CHOICES)
    bitrate = models.CharField(max_length=20, help_text='e.g., 1500k, 3000k')
    file_path = models.CharField(max_length=500, help_text='Path to .m3u8 manifest')
    is_ready = models.BooleanField(default=False, help_text='Conversion completed')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('video', 'resolution')
        ordering = ['resolution']

    def __str__(self):
        return f'{self.video.title} - {self.resolution}'
