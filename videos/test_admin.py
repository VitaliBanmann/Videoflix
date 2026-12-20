from io import BytesIO
import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from .models import Genre, Video

User = get_user_model()


class VideoAdminUploadTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username='admin@example.com',
            email='admin@example.com',
            password='Temporary-Admin-Password-586!',
        )
        self.client.force_login(self.admin)
        self.genre = Genre.objects.create(name='Admin Test')

    def test_admin_upload_queues_transcoding_after_commit(self):
        with tempfile.TemporaryDirectory() as media_root:
            response, enqueue, video = self.submit_upload(media_root)
        self.assertEqual(response.status_code, 302)
        enqueue.assert_called_once_with(video.pk)

    def submit_upload(self, media_root):
        with override_settings(MEDIA_ROOT=media_root):
            with patch('videos.signals.enqueue_video_transcode') as enqueue:
                with self.captureOnCommitCallbacks(execute=True):
                    response = self.client.post(
                        reverse('admin:videos_video_add'),
                        self.upload_form_data(),
                    )
            self.assert_admin_post_accepted(response)
            video = Video.objects.get(title='Admin upload test')
        return response, enqueue, video

    def assert_admin_post_accepted(self, response):
        if response.status_code == 302:
            return
        errors = response.context['adminform'].form.errors
        inline_errors = [
            formset.non_form_errors()
            for formset in response.context['inline_admin_formsets']
        ]
        raise AssertionError(
            f'Admin form errors: {errors}; {inline_errors}',
        )

    def upload_form_data(self):
        data = {
            'title': 'Admin upload test',
            'description': 'Exercise the admin upload flow.',
            'genre': str(self.genre.pk),
            'duration': '30',
            'views': '0',
            'is_published': '',
        }
        data.update(self.media_form_data())
        data.update(self.inline_form_data())
        return data

    def media_form_data(self):
        return {
            'original_file': SimpleUploadedFile(
                'source.mp4',
                b'test-video',
                content_type='video/mp4',
            ),
            'thumbnail': self.create_thumbnail(),
        }

    def inline_form_data(self):
        return {
            'resolutions-TOTAL_FORMS': '3',
            'resolutions-INITIAL_FORMS': '0',
            'resolutions-MIN_NUM_FORMS': '0',
            'resolutions-MAX_NUM_FORMS': '1000',
        }

    def create_thumbnail(self):
        image_buffer = BytesIO()
        Image.new('RGB', (1, 1)).save(image_buffer, format='JPEG')
        return SimpleUploadedFile(
            'thumbnail.jpg',
            image_buffer.getvalue(),
            content_type='image/jpeg',
        )
