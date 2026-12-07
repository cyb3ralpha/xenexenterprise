"""Media library: every uploaded file, where it is used, and safe uploads.

Files come from two places: images bundled with the site in media/ (read-only
on Vercel) and uploads stored in the database (StoredFile). Anything under
private/ is never listed here.
"""
import io
import mimetypes
import os
import secrets

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import models
from django.urls import reverse
from django.utils import timezone

IMAGE_EXTS = {"jpg", "jpeg", "png", "webp", "gif"}
MAX_BYTES = 4 * 1024 * 1024
PRIVATE = "private/"

# model -> (dashboard module key, label) for "used by" links
MODULE_FOR = {
    "blogpost": ("blog", "Blog post"),
}


def _kind(name):
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    return "image" if ext in IMAGE_EXTS else "document"


def all_files():
    """{name: {name, size, created, source, kind}} for every public uploaded file."""
    from core.models import StoredFile
    files = {}
    root = str(settings.MEDIA_ROOT)
    if os.path.isdir(root):
        for dirpath, _, names in os.walk(root):
            for n in names:
                full = os.path.join(dirpath, n)
                rel = os.path.relpath(full, root).replace(os.sep, "/")
                if rel.startswith(PRIVATE) or n.startswith("."):
                    continue
                st = os.stat(full)
                files[rel] = {"name": rel, "size": st.st_size, "source": "bundled", "kind": _kind(rel),
                              "created": timezone.datetime.fromtimestamp(st.st_mtime, tz=timezone.get_current_timezone())}
    for row in StoredFile.objects.exclude(name__startswith=PRIVATE).values("name", "size", "created_at"):
        files[row["name"]] = {"name": row["name"], "size": row["size"], "source": "uploaded",
                              "kind": _kind(row["name"]), "created": row["created_at"]}
    return files


def usage_map(user):
    """{file name: [(label, edit url or None)]} across all content that can hold a file."""
    from django.apps import apps
    used = {}
    for model in apps.get_app_config("core").get_models():
        if model._meta.model_name in ("mediaasset", "storedfile"):
            continue  # the library's own records don't count as "using" a file
        key, label = MODULE_FOR.get(model._meta.model_name, (None, model._meta.verbose_name.capitalize()))
        file_fields = [f.name for f in model._meta.fields if isinstance(f, models.FileField)]
        path_fields = [f.name for f in model._meta.fields
                       if isinstance(f, models.CharField) and f.name == "image"]  # stored as a path
        if not file_fields and not path_fields:
            continue
        can_open = key and user.has_perm(f"core.view_{model._meta.model_name}")
        for row in model._default_manager.values("pk", *file_fields, *path_fields):
            for f in file_fields + path_fields:
                value = (row.get(f) or "").strip()
                if not value:
                    continue
                for prefix in ("/media/", "media/", "uploads/"):
                    if value.startswith(prefix):
                        value = value[len(prefix):]
                url = reverse("control:edit", args=[key, row["pk"]]) if can_open else None
                used.setdefault(value, []).append((f"{label} #{row['pk']}", url))
    return used


def validate_image(upload):
    """Return (bytes, ext, width, height) or raise ValueError with a friendly message."""
    from PIL import Image, UnidentifiedImageError
    if upload.size > MAX_BYTES:
        raise ValueError("The file is too large (max 4 MB).")
    ext = upload.name.rsplit(".", 1)[-1].lower() if "." in upload.name else ""
    if ext not in IMAGE_EXTS:
        raise ValueError("Upload a JPG, PNG, WebP or GIF image.")
    data = upload.read()
    try:
        with Image.open(io.BytesIO(data)) as img:
            img.verify()
        with Image.open(io.BytesIO(data)) as img:
            fmt, (w, h) = (img.format or "").lower(), img.size
    except (UnidentifiedImageError, OSError, SyntaxError):
        raise ValueError("That file isn't a valid image.")
    real = {"jpeg": "jpg", "png": "png", "webp": "webp", "gif": "gif"}.get(fmt)
    if real is None:
        raise ValueError("Upload a JPG, PNG, WebP or GIF image.")
    return data, real, w, h


def save_upload(upload, user, category="general", title="", alt=""):
    from core.cms_models import MediaAsset
    data, ext, w, h = validate_image(upload)
    name = default_storage.save(f"library/{secrets.token_hex(10)}.{ext}", ContentFile(data))
    return MediaAsset.objects.create(file=name, title=title[:150] or os.path.splitext(upload.name)[0][:150],
                                     alt_text=alt[:200], category=category, width=w, height=h, size=len(data),
                                     uploaded_by=user.get_username())


def delete_file(name):
    """Delete an uploaded (database) file. Bundled files are part of the site and can't be deleted."""
    from core.cms_models import MediaAsset
    from core.models import StoredFile
    if name.startswith(PRIVATE) or ".." in name:
        raise ValueError("This file can't be deleted here.")
    deleted = StoredFile.objects.filter(name=name).delete()[0]
    if not deleted and not getattr(settings, "DB_MEDIA_STORAGE", False):
        if os.path.isfile(os.path.join(str(settings.MEDIA_ROOT), name)) and name.startswith("library/"):
            default_storage.delete(name)
            deleted = 1
    MediaAsset.objects.filter(file=name).delete()
    if not deleted:
        raise ValueError("Files bundled with the website can't be deleted from the dashboard.")


def content_type(name):
    return mimetypes.guess_type(name)[0] or "application/octet-stream"
