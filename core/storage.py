"""Media storage that works on Vercel's read-only filesystem.

* Files shipped in the repo's media/ folder are read from disk.
* New uploads are written to the database (StoredFile) when DB_MEDIA_STORAGE
  is on (the default on Vercel), otherwise to disk as usual.
* Every file is served at MEDIA_URL by core.views.media.
"""
import mimetypes
import os

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage
from django.utils.deconstruct import deconstructible


@deconstructible
class HybridMediaStorage(FileSystemStorage):

    def _use_db(self):
        return getattr(settings, "DB_MEDIA_STORAGE", False)

    def _db_file(self, name):
        from .models import StoredFile
        return StoredFile.objects.filter(name=name.replace("\\", "/")).first()

    def _on_disk(self, name):
        try:
            return os.path.isfile(self.path(name))
        except Exception:
            return False

    def _open(self, name, mode="rb"):
        if self._on_disk(name):
            return super()._open(name, mode)
        obj = self._db_file(name)
        if obj is None:
            raise FileNotFoundError(name)
        f = ContentFile(bytes(obj.content), name=name)
        return f

    def _save(self, name, content):
        if not self._use_db():
            return super()._save(name, content)
        from .models import StoredFile
        name = name.replace("\\", "/")
        content.seek(0)
        data = content.read()
        ctype = getattr(content, "content_type", None) or mimetypes.guess_type(name)[0] or ""
        StoredFile.objects.create(name=name, content=data, content_type=ctype, size=len(data))
        return name

    def exists(self, name):
        if self._on_disk(name):
            return True
        if self._use_db():
            from .models import StoredFile
            return StoredFile.objects.filter(name=name.replace("\\", "/")).exists()
        return False

    def delete(self, name):
        if self._use_db():
            from .models import StoredFile
            StoredFile.objects.filter(name=name.replace("\\", "/")).delete()
        if not self._use_db() and self._on_disk(name):
            super().delete(name)

    def size(self, name):
        if self._on_disk(name):
            return super().size(name)
        obj = self._db_file(name)
        return obj.size if obj else 0
