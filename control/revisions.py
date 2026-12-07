"""Revision history: a copy of a record is kept each time it is saved in the dashboard.

Restoring a revision writes the old values back and records a new revision, so
a restore can itself be undone.
"""
import json
import logging

from django.contrib.contenttypes.models import ContentType
from django.core import serializers
from django.db import transaction

from .models import ContentRevision

log = logging.getLogger(__name__)
KEEP = 25  # revisions kept per record


def _serialize(obj):
    return json.loads(serializers.serialize("json", [obj]))[0]


def for_object(obj, limit=KEEP):
    ct = ContentType.objects.get_for_model(obj)
    return list(ContentRevision.objects.filter(content_type=ct, object_id=str(obj.pk))
                .select_related("user")[:limit])


def ensure_baseline(obj):
    """Before the first dashboard edit of an older record, keep its current version."""
    ct = ContentType.objects.get_for_model(obj)
    if not ContentRevision.objects.filter(content_type=ct, object_id=str(obj.pk)).exists():
        ContentRevision.objects.create(content_type=ct, object_id=str(obj.pk), data=_serialize(obj),
                                       summary="Version before dashboard history started", username="system")


def snapshot(request, obj, summary=""):
    try:
        ct = ContentType.objects.get_for_model(obj)
        user = request.user if request.user.is_authenticated else None
        ContentRevision.objects.create(content_type=ct, object_id=str(obj.pk), data=_serialize(obj),
                                       summary=summary[:300], user=user,
                                       username=user.get_username() if user else "")
        old = ContentRevision.objects.filter(content_type=ct, object_id=str(obj.pk)).values_list("pk", flat=True)[KEEP:]
        ContentRevision.objects.filter(pk__in=list(old)).delete()
    except Exception:  # history must never block saving
        log.warning("Could not save revision", exc_info=True)


def restore(revision, model):
    """Write the revision's values back to the record. Raises ValueError if it can't be applied."""
    if revision.content_type.model_class() is not model:
        raise ValueError("This revision belongs to a different kind of record.")
    try:
        with transaction.atomic():
            for item in serializers.deserialize("json", json.dumps([revision.data])):
                if str(item.object.pk) != revision.object_id:
                    raise ValueError("Revision does not match this record.")
                item.save()
                return item.object
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("This version can't be restored any more (the data it refers to has changed).") from exc
    raise ValueError("Empty revision.")
