from functools import partial

from django.db import transaction
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from .models import Video, VideoResolution
from .tasks import enqueue_video_transcode


@receiver(pre_save, sender=Video)
def detect_original_file_change(sender, instance, **kwargs):
    instance._transcode_original_changed = is_original_file_changed(
        sender,
        instance,
        kwargs.get('update_fields'),
    )


def is_original_file_changed(sender, instance, update_fields):
    if update_fields is not None and 'original_file' not in update_fields:
        return False
    if instance._state.adding:
        return bool(instance.original_file)
    return persisted_original_file_changed(sender, instance)


def persisted_original_file_changed(sender, instance):
    if not instance.original_file:
        return False
    previous = (
        sender.objects.filter(pk=instance.pk)
        .values_list(
            'original_file',
            flat=True,
        )
        .first()
    )
    return instance.original_file.name != previous


@receiver(post_save, sender=Video)
def queue_video_transcode(sender, instance, **kwargs):
    if getattr(instance, '_transcode_original_changed', False):
        VideoResolution.objects.filter(video=instance).update(is_ready=False)
        if instance.duration is not None:
            Video.objects.filter(pk=instance.pk).update(duration=None)
            instance.duration = None
        transaction.on_commit(partial(enqueue_video_transcode, instance.pk))
