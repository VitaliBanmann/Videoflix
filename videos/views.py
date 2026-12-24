import re
from pathlib import Path

from django.http import FileResponse, Http404
from django.db.models import Count, Q
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from .models import Video
from .serializers import VideoListSerializer
from .utils import get_media_file, get_ready_resolution
from .tasks import RENDITIONS


class VideoListView(ListAPIView):
    serializer_class = VideoListSerializer
    pagination_class = None
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return (
            Video.objects.filter(is_published=True)
            .annotate(
                ready_count=Count(
                    'resolutions',
                    filter=Q(
                        resolutions__is_ready=True,
                        resolutions__resolution__in=[item[0] for item in RENDITIONS],
                    ),
                )
            )
            .filter(ready_count=len(RENDITIONS))
            .select_related('genre')
            .order_by('-created_at')
        )


class HLSManifestView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, movie_id, resolution):
        rendition = get_ready_resolution(movie_id, resolution)
        manifest_path = get_media_file(rendition.file_path)
        return FileResponse(
            manifest_path.open('rb'), content_type='application/vnd.apple.mpegurl'
        )


class HLSSegmentView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, movie_id, resolution, segment):
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*\.ts', segment):
            raise Http404('Video segment not found.')
        rendition = get_ready_resolution(movie_id, resolution)
        segment_path = get_media_file(Path(rendition.file_path).parent / segment)
        return FileResponse(segment_path.open('rb'), content_type='video/MP2T')
