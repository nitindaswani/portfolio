from django.db import models
from django.utils.text import slugify
from urllib.parse import urlsplit

class Project(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField()
    image = models.ImageField(upload_to='projects/', blank=True, null=True)
    tech_stack = models.CharField(max_length=200, help_text="Comma-separated tech stack")
    link = models.URLField(blank=True, null=True)
    github_link = models.URLField(blank=True, null=True, help_text="GitHub repository link")
    category = models.CharField(max_length=50)
    slug = models.SlugField(max_length=220, unique=True, blank=True, null=True)
    short_title = models.CharField(max_length=70, blank=True)
    summary = models.CharField(max_length=240, blank=True)
    problem = models.TextField(blank=True)
    architecture = models.TextField(blank=True)
    workflow = models.TextField(blank=True)
    approach = models.TextField(blank=True)
    outcome = models.TextField(blank=True)
    tradeoffs = models.TextField(blank=True)
    image_alt = models.CharField(max_length=180, blank=True)
    featured = models.BooleanField(default=False)
    sort_order = models.PositiveIntegerField(default=100)
    artwork = models.CharField(max_length=30, blank=True, choices=[
        ("visionvote", "VisionVote"),
        ("sheesho", "Sheesho"),
        ("ask-nitin", "Ask Nitin"),
        ("face-recognition", "Face Recognition"),
    ])

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title) or "project"
            slug = base
            number = 2
            while type(self).objects.exclude(pk=self.pk).filter(slug=slug).exists():
                slug = f"{base}-{number}"
                number += 1
            self.slug = slug
        return super().save(*args, **kwargs)

    @property
    def display_title(self):
        return self.short_title or self.title

    @property
    def stack(self):
        return [part.strip() for part in self.tech_stack.split(",") if part.strip()]

    @property
    def case_study_sections(self):
        sections = (
            ("problem", "Problem", self.problem),
            ("architecture", "Architecture", self.architecture),
            ("workflow", "How it works", self.workflow),
            ("approach", "Engineering decisions", self.approach),
            ("outcome", "Outcome", self.outcome),
            ("tradeoffs", "Trade-offs", self.tradeoffs),
        )
        return [section for section in sections if section[2]]

    @property
    def repository_url(self):
        if self.github_link:
            try:
                parts = urlsplit(self.github_link)
                if (parts.scheme == "https" and parts.netloc == "github.com"
                        and len(parts.path.strip("/").split("/")) == 2):
                    return self.github_link
            except ValueError:
                pass
        return ""

    def __str__(self):
        return self.title

class Skill(models.Model):
    name = models.CharField(max_length=100)
    category = models.CharField(max_length=100)
    projects = models.ManyToManyField(Project, blank=True, related_name='skills')

    def __str__(self):
        return f"{self.name} ({self.category})"

class TimelineEvent(models.Model):
    date = models.CharField(max_length=50)
    title = models.CharField(max_length=200)
    description = models.TextField()
    category = models.CharField(max_length=100)

    def __str__(self):
        return f"{self.date} - {self.title}"


class Experience(models.Model):
    company = models.CharField(max_length=200)
    role = models.CharField(max_length=200)
    duration = models.CharField(max_length=100)
    location = models.CharField(max_length=200)
    description = models.TextField()

    def __str__(self):
        return f"{self.role} at {self.company}"


class Education(models.Model):
    degree = models.CharField(max_length=200)
    institution = models.CharField(max_length=200)
    duration = models.CharField(max_length=100)
    status = models.CharField(max_length=100)

    def __str__(self):
        return f"{self.degree} from {self.institution}"


class Achievement(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField()

    def __str__(self):
        return self.title
