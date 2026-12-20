from importlib import import_module

from django.apps import AppConfig


class VideosConfig(AppConfig):
    name = 'videos'

    def ready(self):
        import_module('videos.signals')
