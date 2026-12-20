from rest_framework import serializers

from .models import Video


class VideoListSerializer(serializers.ModelSerializer):
    thumbnail_url = serializers.SerializerMethodField()
    category = serializers.SerializerMethodField()

    class Meta:
        model = Video
        fields = (
            'id',
            'created_at',
            'title',
            'description',
            'thumbnail_url',
            'category',
        )

    def get_thumbnail_url(self, video):
        if not video.thumbnail:
            return ''
        request = self.context.get('request')
        url = video.thumbnail.url
        return request.build_absolute_uri(url) if request else url

    def get_category(self, video):
        return video.genre.name if video.genre else ''
