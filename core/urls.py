from django.urls import path

from . import views
from .assistant import ask_nitin

urlpatterns = [
    path("healthz/", views.health, name="health"),
    path("", views.index, name="index"),
    path("projects/", views.project_list, name="projects"),
    path("projects/<slug:slug>/", views.project_detail, name="project_detail"),
    path("about/", views.about, name="about"),
    path("resume/", views.resume, name="resume"),
    path("terminal/", views.terminal, name="terminal"),
    path("ask/", views.ask_page, name="ask"),
    path("contact/", views.contact, name="contact"),
    path("api/ask/", ask_nitin, name="ask_nitin"),
]
