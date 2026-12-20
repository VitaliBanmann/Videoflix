from pathlib import Path

from django.conf import settings
from django.http import Http404

from .models import VideoResolution


def get_ready_resolution(movie_id, resolution):
    try:
        return VideoResolution.objects.get(
            video_id=movie_id,
            video__is_published=True,
            resolution=resolution,
            is_ready=True,
        )
    except VideoResolution.DoesNotExist as error:
        raise Http404('Video resolution not found.') from error


def get_media_file(relative_path):
    media_root = Path(settings.MEDIA_ROOT).resolve()
    relative_path = Path(relative_path)
    if relative_path.is_absolute():
        raise Http404('Media file not found.')
    file_path = (media_root / relative_path).resolve()
    if media_root not in file_path.parents or not file_path.is_file():
        raise Http404('Media file not found.')
    return file_path
