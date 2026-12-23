from django.conf import settings

NAME = "Nitin Daswani"
ROLE = "Python Backend Developer & AI Engineer"
EMAIL = "nitindaswani771@gmail.com"
PHONE = "+917339714141"
PHONE_DISPLAY = "+91 73397 14141"
WHATSAPP_PROFILE = "https://wa.me/" + PHONE.removeprefix("+")
GITHUB_PROFILE = "https://github.com/nitindaswani"
LINKEDIN_PROFILE = "https://www.linkedin.com/in/nitin-daswani-771458339/"
PUBLIC_PORTFOLIO = "https://nitindaswani.pythonanywhere.com/"
LINKTREE_PROFILE = "https://linktr.ee/nitindaswani"
DESCRIPTION = "I build Python backends, Django applications, and AI tools grounded in real projects."


def site(request):
    return {
        "profile_name": NAME,
        "profile_role": ROLE,
        "profile_email": EMAIL,
        "profile_phone": PHONE,
        "profile_phone_display": PHONE_DISPLAY,
        "whatsapp_profile": WHATSAPP_PROFILE,
        "profile_description": DESCRIPTION,
        "github_profile": GITHUB_PROFILE,
        "linkedin_profile": LINKEDIN_PROFILE,
        "site_url": settings.SITE_URL,
        "canonical_url": settings.SITE_URL + request.path if settings.SITE_URL else "",
    }
