# pyrefly: ignore [missing-import]
from django import forms
from django.contrib import admin
# pyrefly: ignore [missing-import]
from .models import Project, Skill, TimelineEvent, Experience, Education, Achievement
from .forms import ProjectArtworkField

admin.site.site_header = "Portfolio studio"
admin.site.site_title = "Portfolio studio"
admin.site.index_title = "Manage your portfolio"


class ProjectForm(forms.ModelForm):
    image = ProjectArtworkField(
        required=False,
        widget=forms.ClearableFileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}),
        help_text="Upload a single-frame JPEG, PNG, or WebP up to 5 MB.",
    )

@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    form = ProjectForm
    list_display = ('title', 'category', 'featured', 'sort_order')
    list_editable = ('featured', 'sort_order')
    list_filter = ('category', 'featured')
    ordering = ('-featured', 'sort_order', 'title')
    search_fields = ('title', 'category', 'tech_stack')
    prepopulated_fields = {'slug': ('title',)}
    fieldsets = (
        ('Overview', {'fields': ('title', 'short_title', 'slug', 'category', 'summary', 'description')}),
        ('Case study', {'fields': (
            'problem', 'architecture', 'workflow', 'approach', 'outcome', 'tradeoffs', 'tech_stack',
        )}),
        ('Artwork', {'fields': ('image', 'image_alt', 'artwork')}),
        ('Links and featured order', {'fields': ('github_link', 'featured', 'sort_order', 'link')}),
    )

    def get_form(self, request, obj=None, change=False, **kwargs):
        form = super().get_form(request, obj, change=change, **kwargs)
        if "github_link" in form.base_fields:
            field = form.base_fields["github_link"]
            field.label = "GitHub repository URL"
            field.help_text = "Paste a public GitHub repository URL. Leave it blank to show Coming soon."
        if "link" in form.base_fields:
            form.base_fields["link"].help_text = "Original project URL kept for reference."
        return form

@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ('name', 'category')
    list_filter = ('category',)
    search_fields = ('name',)
    filter_horizontal = ('projects',)

@admin.register(TimelineEvent)
class TimelineEventAdmin(admin.ModelAdmin):
    list_display = ('date', 'title', 'category')
    search_fields = ('title', 'date')

@admin.register(Experience)
class ExperienceAdmin(admin.ModelAdmin):
    list_display = ('role', 'company', 'duration')
    search_fields = ('role', 'company')

@admin.register(Education)
class EducationAdmin(admin.ModelAdmin):
    list_display = ('degree', 'institution', 'status')
    search_fields = ('degree', 'institution')

@admin.register(Achievement)
class AchievementAdmin(admin.ModelAdmin):
    list_display = ('title',)
    search_fields = ('title',)
