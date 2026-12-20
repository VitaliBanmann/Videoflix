from django.contrib import admin
from .models import Genre, Video, VideoResolution


@admin.register(Genre)
class GenreAdmin(admin.ModelAdmin):
    list_display = ('name', 'created_at')
    search_fields = ('name',)
    ordering = ('name',)


class VideoResolutionInline(admin.TabularInline):
    model = VideoResolution
    extra = 3
    fields = ('resolution', 'bitrate', 'is_ready', 'file_path')
    readonly_fields = ('created_at', 'updated_at')


@admin.register(Video)
class VideoAdmin(admin.ModelAdmin):
    list_display = ('title', 'genre', 'is_published', 'views', 'duration', 'created_at')
    list_filter = ('genre', 'is_published', 'created_at')
    search_fields = ('title', 'description')
    inlines = [VideoResolutionInline]
    fields = (
        'title',
        'description',
        'genre',
        'thumbnail',
        'original_file',
        'duration',
        'views',
        'is_published',
        'created_at',
        'updated_at',
    )
    readonly_fields = ('created_at', 'updated_at')
    ordering = ('-created_at',)


@admin.register(VideoResolution)
class VideoResolutionAdmin(admin.ModelAdmin):
    list_display = ('video', 'resolution', 'bitrate', 'is_ready')
    list_filter = ('resolution', 'is_ready')
    search_fields = ('video__title',)
    ordering = ('-created_at',)
