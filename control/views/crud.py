"""Generic pages for every module: list, add, edit, delete, bulk actions and CSV export.

Every view checks the Django permission for the module and action on the
server, whatever the menu shows.
"""
import csv

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import models, transaction
from django.db.models import Q
from django.forms import inlineformset_factory, modelform_factory
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .. import audit, revisions
from ..forms import DashboardModelForm, style
from ..modules import display_value, get_module
from .base import page, staff_required


def _module(key, user, action):
    module = get_module(key)
    if module is None:
        raise Http404
    if not module.can(user, action):
        raise PermissionDenied
    return module


def _filter_options(module, qs_base):
    out = []
    for name in module.list_filters:
        f = module.field(name)
        if f is None:
            continue
        if f.choices:
            opts = [(str(v), str(l)) for v, l in f.flatchoices]
        elif isinstance(f, models.BooleanField):
            opts = [("1", "Yes"), ("0", "No")]
        elif isinstance(f, models.ForeignKey):
            opts = [(str(o.pk), str(o)) for o in f.related_model._default_manager.all()[:200]]
        else:
            opts = [(str(v), str(v)) for v in qs_base.order_by().values_list(name, flat=True).distinct()[:100] if v]
        out.append({"name": name, "label": module.column_label(name), "options": opts})
    return out


def _apply_filters(module, qs, params):
    active = {}
    for name in module.list_filters:
        value = params.get(name)
        if value in (None, ""):
            continue
        f = module.field(name)
        if isinstance(f, models.BooleanField):
            qs = qs.filter(**{name: value == "1"})
        else:
            qs = qs.filter(**{name: value})
        active[name] = value
    return qs, active


@staff_required
def list_view(request, key):
    module = _module(key, request.user, "view")
    if module.singleton:
        return redirect(module.url("edit", module.model.load().pk))
    base = module.get_queryset()
    qs, active = _apply_filters(module, base, request.GET)
    q = request.GET.get("q", "").strip()
    if q and module.search_fields:
        cond = Q()
        for f in module.search_fields:
            cond |= Q(**{f"{f}__icontains": q})
        qs = qs.filter(cond)
    sort = request.GET.get("sort", "")
    if sort.lstrip("-") in module.list_display and module.sortable(sort.lstrip("-")):
        qs = qs.order_by(sort, "-pk")

    paginator = Paginator(qs, module.per_page)
    pg = paginator.get_page(request.GET.get("page"))
    cols = [{"name": c, "label": module.column_label(c), "sortable": module.sortable(c)} for c in module.list_display]
    rows = []
    for o in pg.object_list:
        cells = [{"html": module.cell(o, c), "is_title": c == module.title_field} for c in module.list_display]
        rows.append({"obj": o, "cells": cells, "title": module.title(o), "subtitle": module.subtitle(o),
                     "badges": [c["html"] for c in cells if "badge-status" in str(c["html"])]})
    filters = _filter_options(module, base)
    for f in filters:
        f["options"] = [(v, l, active.get(f["name"]) == v) for v, l in f["options"]]
    params = request.GET.copy()
    params.pop("page", None)
    sort_params = request.GET.copy()
    sort_params.pop("sort", None)
    sort_params.pop("page", None)
    can_change = module.can(request.user, "change")
    return page(request, "control/list.html", {
        "m": module, "cols": cols, "rows": rows, "page_obj": pg, "q": q, "sort": sort,
        "filters": filters, "active": active, "querystring": params.urlencode(),
        "sort_querystring": sort_params.urlencode(), "total": paginator.count,
        "can_add": module.can(request.user, "add"), "can_change": can_change,
        "can_delete": module.can(request.user, "delete"),
        "bulk": module.bulk_actions if can_change else {},
    }, title=module.label, crumbs=[(module.group, None), (module.label, None)])


def _form_class(module, obj=None):
    form = modelform_factory(module.model, form=DashboardModelForm, fields=module.form_fields_for(obj))
    for name, text in module.labels.items():
        if name in form.base_fields:
            form.base_fields[name].label = text
    return form


def _formset_class(module):
    inl = module.inline
    fs = inlineformset_factory(module.model, inl["model"], fields=inl["fields"], extra=1, can_delete=True)
    return fs


# Technical fields most people never need; shown in a collapsed "Advanced settings" box.
ADVANCED = ("slug", "sort_order", "icon")


def _fieldsets(module, form, obj):
    out = []
    advanced = []
    ro = module.readonly_for(obj)
    for heading, names in module.fieldsets:
        items = []
        for n in names:
            if n in ADVANCED and n not in ro and n in form.fields:
                advanced.append({"readonly": False, "field": form[n]})
                continue
            if n in ro:
                f = module.field(n)
                items.append({"readonly": True, "label": module.column_label(n),
                              "value": display_value(obj, f, n) if obj else "—",
                              "long": isinstance(f, models.TextField)})
            elif n in form.fields:
                items.append({"readonly": False, "field": form[n]})
        out.append((heading, items))
    if advanced:
        out.append(("Advanced settings", advanced))
    for _, items in out:
        _pair_short_fields(items)
    return out


def _is_short(it):
    if it["readonly"]:
        return not it.get("long")
    w = it["field"].field.widget
    return getattr(w, "input_type", None) not in ("checkbox", "file") and w.__class__.__name__ != "Textarea"


def _pair_short_fields(items):
    """Mark runs of short fields so they sit two per row; an odd one out keeps the full width."""
    run = []
    for it in items + [None]:
        if it is not None and _is_short(it):
            run.append(it)
            continue
        for x in run[: len(run) - len(run) % 2]:
            x["half"] = True
        run = []


def _changes(form):
    return [form.fields[n].label or n for n in form.changed_data]


@staff_required
def edit_view(request, key, pk=None):
    creating = pk is None
    module = _module(key, request.user, "add" if creating else "view")
    if module.singleton and not creating:
        module.model.load()  # make sure the one settings record exists
    obj = None if creating else get_object_or_404(module.model, pk=pk)
    can_edit = creating or module.can(request.user, "change")
    Form = _form_class(module, obj)
    data = request.POST if (request.method == "POST" and can_edit) else None
    files = request.FILES if data is not None else None
    form = Form(data, files, instance=obj)
    if not can_edit:
        for f in form.fields.values():
            f.disabled = True
    formset = None
    if module.inline and obj is not None:
        FS = _formset_class(module)
        formset = FS(data, instance=obj, prefix="items")
        for f in formset.forms:
            style(f)
            if "text" in f.fields:
                f.fields["text"].widget.attrs["rows"] = 2
            if "extra" in f.fields:
                f.fields["extra"].widget.attrs["rows"] = 2

    if data is not None:
        valid = form.is_valid() and (formset is None or formset.is_valid())
        if valid:
            if not creating:
                revisions.ensure_baseline(module.model._default_manager.get(pk=obj.pk))
            with transaction.atomic():
                saved = form.save()
                if formset is not None:
                    formset.instance = saved
                    formset.save()
            changed = _changes(form) + (["items"] if formset is not None and formset.has_changed() else [])
            revisions.snapshot(request, saved, "Created" if creating else
                               ("Edited: " + ", ".join(str(c) for c in changed) if changed else "Saved without changes"))
            audit.record(request, "create" if creating else "update", obj=saved, module=module.label,
                         metadata={"fields": changed} if changed else {})
            messages.success(request, "Saved. Your changes are live on the website." if module.singleton else
                             f"{module.singular.capitalize()} “{saved}” {'created' if creating else 'saved'}.")
            if "_continue" in request.POST or creating or module.singleton:
                return redirect(module.url("edit", saved.pk))
            return redirect(module.url("list"))
        messages.error(request, "Please fix the highlighted problems below.")

    title = f"New {module.singular}" if creating else module.title(obj)
    return page(request, "control/form.html", {
        "m": module, "obj": obj, "form": form, "fieldsets": _fieldsets(module, form, obj), "formset": formset,
        "can_edit": can_edit, "can_delete": obj is not None and module.can(request.user, "delete"),
        "object_actions": module.object_actions(request, obj) if obj is not None and can_edit else [],
        "related": module.related_links(obj) if obj is not None else [],
        "note": module.object_note(obj),
        "history": revisions.for_object(obj) if obj is not None else [],
        "section_help": getattr(module, "section_help", {}),
    }, title=title, crumbs=[(module.group, None), (title, None)] if module.singleton
       else [(module.label, module.url("list")), (title, None)])


@staff_required
def delete_view(request, key, pk):
    module = _module(key, request.user, "delete")
    obj = get_object_or_404(module.model, pk=pk)
    related = []
    for rel in module.opts.related_objects:
        if rel.on_delete == models.CASCADE:
            n = getattr(obj, rel.get_accessor_name()).count() if rel.one_to_many else 0
            if n:
                related.append(f"{n} {rel.related_model._meta.verbose_name_plural}")
    if request.method == "POST":
        name = str(obj)
        audit.record(request, "delete", obj=obj, module=module.label)
        obj.delete()
        messages.success(request, f"{module.singular.capitalize()} “{name}” deleted.")
        return redirect(module.url("list"))
    return page(request, "control/confirm_delete.html", {"m": module, "obj": obj, "related": related},
                title=f"Delete {module.singular}", crumbs=[(module.label, module.url("list")), ("Delete", None)])


@staff_required
@require_POST
def bulk_view(request, key):
    module = _module(key, request.user, "change")
    action = request.POST.get("action", "")
    ids = [i for i in request.POST.getlist("ids") if i.isdigit()]
    if action == "delete":
        if not module.can(request.user, "delete"):
            raise PermissionDenied
        qs = module.model._default_manager.filter(pk__in=ids)
        n = qs.count()
        for o in qs:
            audit.record(request, "delete", obj=o, module=module.label, message="Bulk delete")
        qs.delete()
        messages.success(request, f"{n} item(s) deleted.")
        return redirect(request.POST.get("back") or module.url("list"))
    if action not in module.bulk_actions or not ids:
        messages.warning(request, "Select at least one item and an action.")
        return redirect(request.POST.get("back") or module.url("list"))
    label, updates, audit_action = module.bulk_actions[action]
    qs = module.model._default_manager.filter(pk__in=ids)
    objs = list(qs)
    n = qs.update(**updates)
    if hasattr(module, "after_bulk"):  # e.g. orders: give or remove course access
        module.after_bulk(request, action, [o.pk for o in objs])
    for o in objs:
        audit.record(request, audit_action, obj=o, module=module.label, message=f"Bulk: {label}")
    messages.success(request, f"{label}: {n} item(s) updated.")
    back = request.POST.get("back", "")
    home = reverse("control:overview")
    return redirect(back if back.startswith(home) else module.url("list"))


@staff_required
def export_view(request, key):
    module = _module(key, request.user, "view")
    if not module.export_fields:
        raise Http404
    qs, _ = _apply_filters(module, module.get_queryset(), request.GET)
    q = request.GET.get("q", "").strip()
    if q and module.search_fields:
        cond = Q()
        for f in module.search_fields:
            cond |= Q(**{f"{f}__icontains": q})
        qs = qs.filter(cond)
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="xenex-{module.key}-{timezone.localdate():%Y-%m-%d}.csv"'
    w = csv.writer(response)
    w.writerow([module.column_label(f) for f in module.export_fields])
    n = 0
    for obj in qs.iterator(chunk_size=500):
        row = []
        for f in module.export_fields:
            field = module.field(f)
            v = getattr(obj, f)
            if field is not None and field.choices:
                v = getattr(obj, f"get_{f}_display")()
            elif hasattr(v, "strftime"):
                v = timezone.localtime(v).strftime("%Y-%m-%d %H:%M") if hasattr(v, "hour") else v.strftime("%Y-%m-%d")
            text = "" if v is None else str(v)
            if text[:1] in ("=", "+", "-", "@"):  # stop spreadsheet formula injection
                text = "'" + text
            row.append(text)
        w.writerow(row)
        n += 1
    audit.record(request, "export", module=module.label, message=f"Exported {n} rows to CSV")
    return response


@staff_required
@require_POST
def object_action_view(request, key, pk, action):
    module = _module(key, request.user, "change")
    obj = get_object_or_404(module.model, pk=pk)
    allowed = [a[0] for a in module.object_actions(request, obj)]
    if action not in allowed:
        raise PermissionDenied
    msg = module.run_object_action(request, obj, action)
    messages.success(request, msg)
    return redirect(module.url("edit", obj.pk))


@staff_required
@require_POST
def restore_view(request, key, pk, rev):
    from ..models import ContentRevision
    module = _module(key, request.user, "change")
    obj = get_object_or_404(module.model, pk=pk)
    revision = get_object_or_404(ContentRevision, pk=rev, object_id=str(obj.pk))  # no cross-record access
    try:
        restored = revisions.restore(revision, module.model)
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect(module.url("edit", obj.pk))
    when = timezone.localtime(revision.created_at).strftime("%d %b %Y, %H:%M")
    revisions.snapshot(request, restored, f"Restored the version from {when}")
    audit.record(request, "restore", obj=restored, module=module.label, message=f"Restored version from {when}")
    messages.success(request, f"Restored the version from {when}.")
    return redirect(module.url("edit", obj.pk))
