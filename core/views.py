import re
from datetime import UTC, datetime

import httpx
from django.conf import settings
from django.contrib import messages
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import cache_control
from django.views.decorators.gzip import gzip_page
from django.views.decorators.http import condition, require_http_methods

from .assistant import allowed, ask_once
from .forms import AskForm, ContactForm
from .models import Achievement, Education, Experience, Project, Skill, TimelineEvent


def health(request):
    return HttpResponse("ok", content_type="text/plain")


def projects_in_order():
    return Project.objects.order_by("-featured", "sort_order", "id")


def journey_context():
    return {
        "timeline": TimelineEvent.objects.order_by("id"),
        "experiences": Experience.objects.order_by("-id"),
        "education": Education.objects.order_by("-id"),
        "achievements": Achievement.objects.order_by("-id"),
        "skills": Skill.objects.order_by("category", "id"),
    }


@gzip_page
def index(request):
    return render(request, "index.html", {
        **journey_context(),
        "featured": projects_in_order().filter(featured=True),
        "page": "home",
    })


@gzip_page
def project_list(request):
    projects = projects_in_order()
    categories = Project.objects.order_by("category").values_list("category", flat=True).distinct()
    query = request.GET.get("q", "")[:100].strip()
    category = request.GET.get("category", "")[:50].strip()
    if query:
        for word in query.split()[:8]:
            projects = projects.filter(
                Q(title__icontains=word) | Q(short_title__icontains=word)
                | Q(summary__icontains=word) | Q(description__icontains=word)
                | Q(tech_stack__icontains=word) | Q(category__icontains=word)
                | Q(architecture__icontains=word) | Q(workflow__icontains=word)
                | Q(approach__icontains=word)
            )
    if category in categories:
        projects = projects.filter(category=category)
    else:
        category = ""
    return render(request, "projects.html", {
        "projects": projects, "categories": categories, "query": query,
        "category": category, "page": "projects",
    })


@gzip_page
def project_detail(request, slug):
    project = get_object_or_404(Project, slug=slug)
    return render(request, "project.html", {"project": project, "page": "projects"})


@gzip_page
def about(request):
    return render(request, "about.html", {**journey_context(), "page": "about"})


RESUME_PATH = settings.BASE_DIR / "static" / "files" / "Nitin_Daswani_Resume.pdf"


def resume_modified(request):
    return datetime.fromtimestamp(RESUME_PATH.stat().st_mtime, tz=UTC)


@cache_control(public=True, max_age=3600)
@condition(last_modified_func=resume_modified)
def resume(request):
    return HttpResponse(
        RESUME_PATH.read_bytes(),
        content_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{RESUME_PATH.name}"'},
    )


@gzip_page
def terminal(request):
    return render(request, "terminal.html", {
        "page": "terminal", "skill_names": list(Skill.objects.values_list("name", flat=True)),
    })


@require_http_methods(["GET", "POST"])
def ask_page(request):
    form = AskForm(request.POST if request.method == "POST" else None)
    reply = error = ""
    if request.method == "POST" and form.is_valid():
        reply, error = ask_once(request, form.cleaned_data["question"])
    return render(request, "ask.html", {"page": "ask", "form": form, "reply": reply, "error": error})


@require_http_methods(["GET", "POST"])
def contact(request):
    form = ContactForm(request.POST if request.method == "POST" else None)
    form_id = settings.FORMSPREE_FORM_ID
    configured = bool(re.fullmatch(r"[a-zA-Z0-9]{6,32}", form_id))
    if request.method == "POST" and form.is_valid():
        if not configured:
            form.add_error(None, "The contact form is offline. You can reach me by email.")
        elif not allowed(request, "contact", 5, 3600):
            form.add_error(None, "Please try again later or use the email link.")
        else:
            try:
                response = httpx.post(
                    f"https://formspree.io/f/{form_id}", json=form.cleaned_data,
                    headers={"Accept": "application/json"}, timeout=8.0,
                )
                response.raise_for_status()
            except httpx.HTTPError:
                form.add_error(None, "Your message could not be sent. Please try again or email me directly.")
            else:
                messages.success(request, "Your message was sent.")
                return redirect("contact")
    return render(request, "contact.html", {"page": "contact", "form": form, "configured": configured})


def csrf_failure(request, reason=""):
    if request.path == reverse("ask_nitin"):
        return JsonResponse({"status": "error", "message": "Reload this page before trying again."}, status=403)
    return render(request, "403.html", status=403)
