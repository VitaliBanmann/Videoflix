import shutil
import subprocess
import tempfile
import os
from pathlib import Path
from unittest import skipUnless
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from .models import Video, VideoResolution
from .tasks import enqueue_video_transcode, transcode_video

SYNTHETIC_VIDEO_ARGS = (
    'ffmpeg',
    '-y',
    '-f',
    'lavfi',
    '-i',
    'color=c=black:s=640x360:d=1',
    '-c:v',
    'libx264',
    '-pix_fmt',
    'yuv420p',
    '-an',
)


class VideoTranscodingTests(TestCase):
    def test_upload_queues_transcoding_after_commit(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                self.assert_video_queued()

    def test_only_original_file_changes_queue_transcoding(self):
        video = Video.objects.create(title='Metadata-only', duration=1)
        with patch('videos.signals.enqueue_video_transcode') as enqueue:
            video.title = 'Updated metadata'
            video.save(update_fields=['title'])
        enqueue.assert_not_called()
        self.assert_original_file_change_queues(video)

    def assert_original_file_change_queues(self, video):
        with patch('videos.signals.enqueue_video_transcode') as enqueue:
            with self.captureOnCommitCallbacks(execute=True):
                video.original_file = SimpleUploadedFile(
                    'replacement.mp4',
                    b'video',
                )
                video.save(update_fields=['original_file'])
        enqueue.assert_called_once_with(video.pk)

    def assert_video_queued(self):
        with patch('videos.signals.enqueue_video_transcode') as enqueue:
            with self.captureOnCommitCallbacks(execute=True):
                video = self.create_video_with_original_file()
        enqueue.assert_called_once_with(video.id)

    def create_video_with_original_file(self):
        original_file = SimpleUploadedFile('source.mp4', b'video')
        return Video.objects.create(
            title='Queued',
            duration=1,
            original_file=original_file,
        )

    def test_enqueue_uses_default_queue_and_long_video_timeout(self):
        with patch('videos.tasks.django_rq.get_queue') as get_queue:
            enqueue_video_transcode(42)
        get_queue.assert_called_once_with('default')
        get_queue.return_value.enqueue.assert_called_once_with(
            transcode_video,
            42,
            job_timeout=86400,
        )

    @skipUnless(
        os.name == 'nt',
        'This worker configuration is Windows-specific.',
    )
    def test_windows_uses_worker_without_fork(self):
        from django_rq.workers import get_worker_class
        from rq.worker import SimpleWorker

        self.assertIs(get_worker_class(), SimpleWorker)

    @skipUnless(shutil.which('ffmpeg'), 'FFmpeg is not installed.')
    def test_transcode_creates_ready_hls_renditions(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                video = self.create_synthetic_video(media_root)
                transcode_video(video.id)
                video.refresh_from_db()
                renditions = list(video.resolutions.order_by('resolution'))
                outputs_exist = self.renditions_exist(media_root, renditions)
        self.assertEqual(
            [item.resolution for item in renditions],
            ['1080p', '480p', '720p'],
        )
        self.assertTrue(all(item.is_ready for item in renditions))
        self.assertTrue(outputs_exist)
        self.assertEqual(video.duration, 1)

    def renditions_exist(self, media_root, renditions):
        return all((Path(media_root) / item.file_path).is_file() for item in renditions)

    def create_synthetic_video(self, media_root):
        source = Path(media_root) / 'uploads' / 'source.mp4'
        source.parent.mkdir()
        self.create_test_source(source)
        return Video.objects.create(
            title='Synthetic',
            duration=1,
            original_file='uploads/source.mp4',
        )

    def create_test_source(self, source):
        subprocess.run(
            self.synthetic_video_command(source),
            check=True,
            capture_output=True,
        )

    def synthetic_video_command(self, source):
        return [*SYNTHETIC_VIDEO_ARGS, str(source)]

    def test_failed_conversion_keeps_all_renditions_unready(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                video = self.create_source_with_ready_rendition(media_root)
                self.assert_conversion_failure_leaves_unready(video)

    def test_unreadable_duration_leaves_video_unready(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                video = self.create_source_with_ready_rendition(media_root)
                with patch('videos.tasks.probe_duration', side_effect=RuntimeError):
                    with self.assertRaises(RuntimeError):
                        transcode_video(video.pk)
                self.assertFalse(video.resolutions.filter(is_ready=True).exists())

    def test_replacing_original_invalidates_duration_and_ready_renditions(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                video = self.create_source_with_ready_rendition(media_root)
                self.assert_original_file_change_queues(video)
                video.refresh_from_db()
                self.assertIsNone(video.duration)
                self.assertFalse(video.resolutions.filter(is_ready=True).exists())

    def create_source_with_ready_rendition(self, media_root):
        source = Path(media_root) / 'uploads' / 'source.mp4'
        source.parent.mkdir()
        source.write_bytes(b'input')
        video = Video.objects.create(
            title='Failure',
            duration=1,
            original_file='uploads/source.mp4',
        )
        self.create_ready_rendition(video)
        return video

    def create_ready_rendition(self, video):
        VideoResolution.objects.create(
            video=video,
            resolution='480p',
            bitrate='1500k',
            file_path='hls/1/480p/index.m3u8',
            is_ready=True,
        )

    def assert_conversion_failure_leaves_unready(self, video):
        error = RuntimeError('FFmpeg failed')
        with patch('videos.tasks.probe_duration', return_value=1), patch(
            'videos.tasks.convert_rendition', side_effect=error
        ):
            with self.assertRaises(RuntimeError):
                transcode_video(video.pk)
        self.assertFalse(video.resolutions.filter(is_ready=True).exists())
