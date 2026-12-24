import tempfile
from datetime import timedelta
from pathlib import Path

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Genre, Video, VideoResolution

User = get_user_model()


class VideoApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='viewer@example.com',
            email='viewer@example.com',
            password='Example-Viewer-Password-942!',
        )
        self.client.cookies['access_token'] = str(
            RefreshToken.for_user(self.user).access_token
        )
        self.genre = Genre.objects.create(name='Drama')

    def create_video(self, title, *, days_ago=0, published=True, genre=None):
        video = Video.objects.create(
            title=title,
            description=f'{title} description',
            genre=genre,
            duration=120,
            is_published=published,
        )
        Video.objects.filter(pk=video.pk).update(
            created_at=timezone.now() - timedelta(days=days_ago),
        )
        return video

    def test_video_list_requires_authentication(self):
        self.client.cookies.clear()
        response = self.client.get('/api/video/')
        self.assertEqual(response.status_code, 401)

    def test_new_video_is_visible_only_after_all_resolutions_are_ready(self):
        video = Video.objects.create(title='Processing')
        self.assertTrue(video.is_published)
        self.assertEqual(self.client.get('/api/video/').data, [])
        for resolution in ('480p', '720p', '1080p'):
            VideoResolution.objects.create(
                video=video,
                resolution=resolution,
                bitrate='1500k',
                file_path=f'hls/{resolution}/index.m3u8',
                is_ready=True,
            )
        self.assertEqual(self.client.get('/api/video/').data[0]['id'], video.id)
        video.is_published = False
        video.save(update_fields=['is_published'])
        self.assertEqual(self.client.get('/api/video/').data, [])

    def test_video_list_returns_published_metadata_as_newest_first_array(self):
        older = self.create_video('Older', days_ago=2, genre=self.genre)
        newer = self.create_video('Newer', days_ago=1)
        self.create_video('Unpublished', published=False)
        self.make_ready(older)
        self.make_ready(newer)
        response = self.client.get('/api/video/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item['id'] for item in response.data], [newer.id, older.id])
        self.assertEqual(response.data[0]['category'], '')
        self.assertEqual(
            set(response.data[1]),
            {'id', 'created_at', 'title', 'description', 'thumbnail_url', 'category'},
        )
        self.assertTrue(response.data[1]['created_at'].endswith('Z'))

    def save_thumbnail(self, media_root, video):
        thumbnail = Path(media_root) / 'thumbnails' / 'poster.jpg'
        thumbnail.parent.mkdir()
        thumbnail.write_bytes(b'poster')
        video.thumbnail.name = 'thumbnails/poster.jpg'
        video.save(update_fields=['thumbnail'])

    def make_ready(self, video):
        for resolution in ('480p', '720p', '1080p'):
            VideoResolution.objects.create(
                video=video,
                resolution=resolution,
                bitrate='1500k',
                file_path=f'hls/{resolution}/index.m3u8',
                is_ready=True,
            )

    def write_rendition_files(self, folder):
        (folder / 'index.m3u8').write_text(
            '#EXTM3U\nsegment-000.ts\n', encoding='utf-8'
        )
        (folder / 'segment-000.ts').write_bytes(b'test-segment')

    def test_video_list_formats_thumbnail_url_and_category_for_frontend(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                video = self.create_video('Drama film', genre=self.genre)
                self.make_ready(video)
                self.save_thumbnail(media_root, video)
                response = self.client.get('/api/video/')
        self.assertEqual(response.data[0]['category'], 'Drama')
        self.assertEqual(
            response.data[0]['thumbnail_url'],
            'http://testserver/media/thumbnails/poster.jpg',
        )

    def create_ready_rendition(self, media_root, *, file_path='hls/1/480p/index.m3u8'):
        video = self.create_video('Streamable', genre=self.genre)
        folder = Path(media_root) / Path(file_path).parent
        folder.mkdir(parents=True)
        self.write_rendition_files(folder)
        return VideoResolution.objects.create(
            video=video,
            resolution='480p',
            bitrate='1500k',
            file_path=file_path,
            is_ready=True,
        )

    def read_stream(self, response):
        body = b''.join(response.streaming_content)
        return body

    def request_rendition(self, rendition, filename):
        path = f'/api/video/{rendition.video_id}/480p/{filename}'
        return self.client.get(path)

    def request_traversal_without_authentication(self, rendition):
        self.client.cookies.clear()
        path = f'/api/video/{rendition.video_id}/480p/index.m3u8'
        unauthenticated = self.client.get(path)
        self.client.cookies['access_token'] = str(
            RefreshToken.for_user(self.user).access_token
        )
        traversal = self.client.get(
            f'/api/video/{rendition.video_id}/480p/%2e%2e.ts',
        )
        return unauthenticated, traversal

    def test_hls_manifest_and_segment_are_served_with_media_types(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                rendition = self.create_ready_rendition(media_root)
                manifest = self.request_rendition(rendition, 'index.m3u8')
                segment = self.request_rendition(rendition, 'segment-000.ts')
                manifest_body = self.read_stream(manifest)
                segment_body = self.read_stream(segment)
        self.assertEqual(manifest.status_code, 200)
        self.assertEqual(manifest['Content-Type'], 'application/vnd.apple.mpegurl')
        self.assertIn(b'segment-000.ts', manifest_body)
        self.assertEqual(segment.status_code, 200)
        self.assertEqual(segment['Content-Type'], 'video/MP2T')
        self.assertEqual(segment_body, b'test-segment')

    def test_streaming_rejects_unauthenticated_or_traversal_requests(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                rendition = self.create_ready_rendition(media_root)
                unauthenticated, traversal = (
                    self.request_traversal_without_authentication(rendition)
                )
        self.assertEqual(unauthenticated.status_code, 401)
        self.assertEqual(traversal.status_code, 404)

    def test_streaming_hides_unpublished_videos_and_unready_resolutions(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                video = self.create_video('Unpublished', published=False)
                VideoResolution.objects.create(
                    video=video,
                    resolution='480p',
                    bitrate='1500k',
                    file_path='hls/unpublished/index.m3u8',
                    is_ready=True,
                )
                missing = self.client.get(f'/api/video/{video.id}/480p/index.m3u8')
        self.assertEqual(missing.status_code, 404)
