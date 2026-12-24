import math
import shutil
import subprocess
from pathlib import Path

import django_rq
from django.conf import settings

from .models import Video, VideoResolution

RENDITIONS = (
    ('480p', 480, '1500k'),
    ('720p', 720, '3000k'),
    ('1080p', 1080, '5000k'),
)


def enqueue_video_transcode(video_id):
    return django_rq.get_queue('default').enqueue(
        transcode_video,
        video_id,
        job_timeout=86400,
    )


def transcode_video(video_id):
    video = Video.objects.get(pk=video_id)
    VideoResolution.objects.filter(video=video).update(is_ready=False)
    media_root = Path(settings.MEDIA_ROOT).resolve()
    source_path = Path(video.original_file.path).resolve()
    output_root = (media_root / 'hls' / str(video.pk)).resolve()
    validate_media_paths(media_root, source_path, output_root)
    duration = probe_duration(source_path)
    prepare_output(video, output_root)
    for label, height, bitrate in RENDITIONS:
        convert_rendition(source_path, output_root / label, height, bitrate)
    video.duration = duration
    video.save(update_fields=['duration'])
    VideoResolution.objects.filter(video=video).update(is_ready=True)


def probe_duration(source_path):
    result = subprocess.run(
        [
            settings.FFPROBE_PATH,
            '-v',
            'error',
            '-show_entries',
            'format=duration',
            '-of',
            'default=noprint_wrappers=1:nokey=1',
            str(source_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    try:
        duration = float(result.stdout.strip())
        if not math.isfinite(duration) or duration <= 0:
            raise ValueError('Duration must be a positive finite number.')
        return math.ceil(duration)
    except ValueError as error:
        raise ValueError(
            f'Invalid video duration: {result.stdout.strip()!r}'
        ) from error


def validate_media_paths(media_root, source_path, output_root):
    if media_root not in source_path.parents or not source_path.is_file():
        raise FileNotFoundError('Original video must exist inside MEDIA_ROOT.')
    if media_root not in output_root.parents:
        raise ValueError('HLS output directory must remain inside MEDIA_ROOT.')


def prepare_output(video, output_root):
    for label, height, bitrate in RENDITIONS:
        prepare_rendition(video, label, bitrate)
    if output_root.exists():
        shutil.rmtree(output_root)
    output_root.mkdir(parents=True)


def prepare_rendition(video, label, bitrate):
    file_path = f'hls/{video.pk}/{label}/index.m3u8'
    rendition, _ = VideoResolution.objects.get_or_create(
        video=video,
        resolution=label,
        defaults={'bitrate': bitrate, 'file_path': file_path},
    )
    rendition.is_ready = False
    rendition.bitrate = bitrate
    rendition.file_path = file_path
    rendition.save(
        update_fields=('is_ready', 'bitrate', 'file_path', 'updated_at'),
    )


def convert_rendition(source_path, output_dir, height, bitrate):
    output_dir.mkdir(parents=True)
    manifest_path = output_dir / 'index.m3u8'
    command = build_ffmpeg_command(
        source_path,
        output_dir,
        manifest_path,
        height,
        bitrate,
    )
    result = subprocess.run(command, capture_output=True, text=True)
    validate_ffmpeg_result(result, manifest_path, output_dir)


def build_ffmpeg_command(source, folder, manifest, height, bitrate):
    return [
        settings.FFMPEG_PATH,
        '-y',
        '-i',
        str(source),
        *video_encoding_options(height, bitrate),
        *hls_playlist_options(folder, manifest),
    ]


def video_encoding_options(height, bitrate):
    options = ['-map', '0:v:0', '-map', '0:a:0?', '-c:v', 'libx264']
    options.extend(['-preset', 'veryfast', '-b:v', bitrate])
    options.extend(['-vf', f'scale=-2:{height}', '-c:a', 'aac', '-b:a', '128k'])
    return options


def hls_playlist_options(folder, manifest):
    return [
        '-hls_time',
        '6',
        '-hls_playlist_type',
        'vod',
        '-hls_segment_filename',
        str(folder / 'segment-%03d.ts'),
        str(manifest),
    ]


def validate_ffmpeg_result(result, manifest_path, output_dir):
    if result.returncode:
        raise RuntimeError(
            f'FFmpeg conversion failed: {result.stderr[-2000:]}',
        )
    manifest_exists = manifest_path.is_file()
    has_segments = any(output_dir.glob('*.ts'))
    if not manifest_exists or not has_segments:
        raise RuntimeError(
            'FFmpeg did not create an HLS manifest and segment.',
        )
