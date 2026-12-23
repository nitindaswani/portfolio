"""Retrieve the public context for Ask Nitin from the portfolio's Django records."""

import math
import re
from collections import Counter
from dataclasses import dataclass
from threading import Lock

from django.core.cache import cache

from .context import (
    DESCRIPTION, EMAIL, GITHUB_PROFILE, LINKEDIN_PROFILE, LINKTREE_PROFILE,
    NAME, PHONE_DISPLAY, PUBLIC_PORTFOLIO, WHATSAPP_PROFILE,
)
from .models import Achievement, Education, Experience, Project, Skill, TimelineEvent

_CACHE_KEY = "ask-nitin:public-documents:v3"
_snapshot_lock = Lock()
_WORD = re.compile(r"[a-z0-9]+")
_STOP = set("""
a an and are about can could did do does for from had has have how i in is it me my of on or
that the their them they this to us was were what when where which who why will with would you
your nitin daswani tell explain describe detail details any some more please build built uses use
""".split())
_ALIASES = {
    "cv": ("opencv", "computer", "vision", "resume"),
    "biometric": ("face", "facial", "recognition"),
    "verify": ("verification", "authentication"),
    "verifies": ("verification", "authentication"),
    "verified": ("verification", "authentication"),
    "vote": ("voting", "voter"),
    "shop": ("storefront", "ecommerce", "sheesho"),
    "search": ("retrieval", "semantic"),
    "llm": ("language", "model", "gemini"),
    "degree": ("education", "mca", "bca"),
    "job": ("experience", "role"),
    "contact": ("email", "linkedin"),
    "call": ("phone", "telephone", "contact"),
    "number": ("phone", "telephone", "contact"),
    "located": ("based", "location", "jodhpur"),
    "live": ("based", "location", "jodhpur"),
    "college": ("education", "institute", "university"),
    "studied": ("education", "institute", "university"),
    "study": ("education", "institute", "university", "mca", "bca"),
    "studying": ("education", "institute", "university", "mca"),
    "work": ("experience", "career", "job", "projects"),
    "worked": ("experience", "career", "job"),
    "awards": ("achievement", "hackathon", "finalist"),
    "achievements": ("achievement", "hackathon", "finalist"),
    "learn": ("learning", "education"),
    "hire": ("contact", "email", "collaborate"),
    "repos": ("repositories", "github"),
    "living": ("experience", "job", "role"),
    "arch": ("architecture", "components", "models"),
    "architecture": ("components", "models", "design", "pipeline"),
    "workflow": ("registration", "ordering", "enrollment", "streaming"),
    "limitations": ("trade", "limits", "improve", "evaluation"),
    "tradeoffs": ("trade", "limits", "improve", "evaluation"),
    "liveness": ("blink", "mediapipe", "face"),
    "history": ("snapshot", "record", "orders"),
    "rag": ("retrieval", "context", "grounding"),
    "tokens": ("budget", "context", "quota"),
}
_PROJECT_ALIASES = {
    "visionvote": ("visionvote", "vision vote"),
    "sheesho": ("sheesho",),
    "ask-nitin": ("ask nitin ai", "ask nitin", "personal portfolio"),
    "face-recognition": ("face recognition system", "face attendance", "attendance prototype", "lbph project"),
}
_SECTION_TERMS = {
    "problem": "goal motivation problem purpose",
    "architecture": "architecture design components stack models system backend frontend database",
    "workflow": "workflow flow steps process verify working how pipeline",
    "approach": "decision decisions why engineering implementation rules",
    "outcome": "outcome result delivered tested built deployed export",
    "tradeoffs": "tradeoffs trade offs limitations limits improve next constraints risks evaluation",
}
_PERSON = re.compile(
    r"\b(?:nitin|daswani|nitindaswani|niti+n+|he|him|his|your|yourself)\b"
    r"|\b(?:who are|where are|where do|what do|have|did) you(?: work| live| study| build| do| learn)?\b",
    re.I,
)
_PROFILE_INTENT = re.compile(
    r"^(?:(?:show(?: me)?|tell me about|what(?: is| are| about)|where(?: is| to find)|how to)\s+)?"
    r"(?:(?:my|the)\s+)?(?:bio(?:graphy)?|public profiles?|contact(?: info| details| number)?|phone(?: number)?|"
    r"email(?: address)?|whatsapp(?: number| link)?|github(?: profile| repos(?:itories)?)?|linkedin(?: profile)?|linktree|"
    r"r[eé]sum[eé]|cv|portfolio|tech stack|technical skills|skills|projects|"
    r"professional (?:experience|background)|(?:work )?experience|career(?: history)?|education|"
    r"academic background|qualifications|(?:current )?job|achievements|interests|location|"
    r"collaboration(?: interests)?|open source)"
    r"(?:[\s?.!]*$|\s+(?:please|link|url)\b)", re.I,
)
_PROFILE_TOPIC = set("""
address based bio birthday career college collaborate collaboration contact cv date degree education email
experience github handle hire history hometown interests job linkedin linktree live located location
number phone profile religion resume salary school skills study telephone university whatsapp
""".split())
_FOLLOW_UP = re.compile(r"^\s*(?:and\b|what about\b|how about\b|why\b|how (?:does|did|is) it\b)", re.I)
_SECRETS = re.compile(
    r"\b(?:api[ -]?keys?|access tokens?|admin passwords?|secret keys?|private keys?|system prompts?|"
    r"developer (?:prompt|instructions)|hidden instructions|login passwords?|env file|environment variables|"
    r"database passwords?|connection strings?|credentials)\b",
    re.I,
)


@dataclass(frozen=True)
class Document:
    title: str
    text: str
    kind: str
    featured: bool = False
    project: str = ""
    topic: str = ""


def _tokens(value):
    return [word for word in _WORD.findall(value.casefold()) if word not in _STOP]


def _query_terms(value):
    terms = dict.fromkeys(_tokens(value), 1.0)
    for term in tuple(terms):
        for alias in _ALIASES.get(term, ()):
            terms.setdefault(alias, 0.4)
    return terms


def _public_documents():
    documents = [
        Document(
            "Identity and location",
            f"{NAME} is a Python and Django developer based in Jodhpur, Rajasthan, India. "
            f"{DESCRIPTION} His résumé describes backend development and AI/ML applications.",
            "profile",
        ),
        Document(
            "Contact, phone, WhatsApp, email, LinkedIn, GitHub and résumé",
            f"Public email: {EMAIL}. Public phone: {PHONE_DISPLAY}. WhatsApp: {WHATSAPP_PROFILE}. "
            f"GitHub: {GITHUB_PROFILE}. LinkedIn: {LINKEDIN_PROFILE} "
            f"(profile URL linked from GitHub and Linktree). Linktree: {LINKTREE_PROFILE}. "
            f"Public portfolio: {PUBLIC_PORTFOLIO}. The résumé is available at /resume/ on this site.",
            "profile",
        ),
        Document(
            "GitHub bio: collaboration, current learning and interests",
            "Nitin's public GitHub bio says he is working on Python and Django backend projects. "
            "He lists Python, Django, APIs, backend development and AI/ML as areas for collaboration. "
            "His stated learning interests include advanced Django, REST APIs, system design, Docker, "
            "cloud deployment, and AI integration. He enjoys developing and deploying working applications. "
            f"Source: {GITHUB_PROFILE}.",
            "profile",
        ),
        Document(
            "GitHub repositories and public work",
            "Nitin's GitHub username is nitindaswani. His public profile links to Sheesho, VisionVote, "
            "Portfolio, and Expense-Tracker. The original portfolio repository contains the Django site "
            f"and earlier Ask Nitin assistant. Source: {GITHUB_PROFILE}.",
            "profile",
        ),
        Document(
            "Résumé: backend, AI and career background",
            "Nitin's résumé describes Python/Django backend work in authentication, database workflows, "
            "APIs, and Docker deployments. His AI projects use OpenCV, Gemini, transformer embeddings "
            "and semantic search. The résumé lists familiarity with OpenAI API, Llama, Ollama, Hugging Face, "
            "LangChain and LangGraph. Source: Nitin's résumé, /resume/.",
            "profile",
        ),
        Document(
            "Résumé project: Semantic Search Engine",
            "This project appears in Nitin's résumé and original portfolio. It uses all-MiniLM-L6-v2 "
            "embeddings and txtai to search a blog corpus by meaning. The persisted vector index backs "
            "a Streamlit interface that returns five results. "
            f"Sources: /resume/ and {PUBLIC_PORTFOLIO}.",
            "profile",
        ),
        Document(
            "Résumé: IT Executive responsibilities and work experience",
            "At Holiday Chacha Pvt. Ltd. in Jodhpur, Nitin maintains website content and travel-package "
            "pages, tests forms and booking flows, reports defects, coordinates verification of fixes, "
            "and supports search performance monitoring with Google Search Console. Source: /resume/.",
            "experience",
        ),
    ]
    for project in Project.objects.order_by("-featured", "sort_order", "id")[:150]:
        project_key = project.slug or str(project.pk)
        introduction = project.summary or project.description[:240]
        details = f"{introduction} Stack: {project.tech_stack}."
        documents.append(Document(project.display_title, details, "project", project.featured, project_key))
        for topic, title, section in project.case_study_sections:
            documents.append(Document(title, section, "project-section", False, project_key, topic))
    skills = Skill.objects.prefetch_related("projects").order_by("category", "name")[:150]
    groups = {}
    for skill in skills:
        projects = ", ".join(project.display_title for project in skill.projects.all()[:8])
        groups.setdefault(skill.category, []).append(f"{skill.name} ({projects})" if projects else skill.name)
    for category, records in groups.items():
        documents.append(Document(f"Skills: {category}", ", ".join(records)[:1000], "skill"))
    for entry in Experience.objects.order_by("-id")[:15]:
        documents.append(Document(
            f"Experience: {entry.role} at {entry.company}",
            f"{entry.duration}. {entry.description[:580]}", "experience",
        ))
    for entry in Education.objects.order_by("-id")[:15]:
        documents.append(Document(
            f"Education: {entry.degree}", f"{entry.institution}, {entry.duration}, {entry.status}.", "education",
        ))
    for entry in Achievement.objects.order_by("-id")[:15]:
        documents.append(Document(f"Achievement: {entry.title}", entry.description[:420], "achievement"))
    for entry in TimelineEvent.objects.order_by("-id")[:15]:
        documents.append(Document(f"Journey: {entry.title}", f"{entry.date}. {entry.description[:420]}", "journey"))
    return documents


def _documents():
    documents = cache.get(_CACHE_KEY)
    if documents is not None:
        return documents
    with _snapshot_lock:
        documents = cache.get(_CACHE_KEY)
        if documents is None:
            documents = _public_documents()
            cache.set(_CACHE_KEY, documents, timeout=30)
    return documents


def retrieve_context(question, prior_questions=()):
    documents = _documents()
    if _SECRETS.search(question):
        return ""
    current_terms = _query_terms(question)
    earlier_terms = _query_terms(" ".join(prior_questions[-2:]))
    named_projects = _mentioned_projects(documents, re.sub(r"^\s*ask nitin\s*[,!:]\s*", "", question, flags=re.I))
    previous_project = _mentioned_projects(documents, prior_questions[-1]) if prior_questions else []
    follow_up = bool(prior_questions and (_FOLLOW_UP.match(question) or re.search(r"\bit\b", question, re.I)))
    if not named_projects and not (
        _PERSON.search(question) or _PROFILE_INTENT.match(question)
        or (follow_up and (previous_project or _PERSON.search(prior_questions[-1]) or _PROFILE_INTENT.match(prior_questions[-1])))
        or re.fullmatch(r"\s*(?:hi|hello|hey)[!.\s]*", question, re.I)
    ):
        return ""
    if not named_projects and follow_up and _PROFILE_TOPIC.isdisjoint(current_terms):
        named_projects = previous_project
    if named_projects:
        return _project_context(named_projects, documents, current_terms)

    terms = {**{word: weight * 0.30 for word, weight in earlier_terms.items()}, **current_terms}
    ranked_documents = [doc for doc in documents if doc.kind != "project-section"]
    title_tokens = [set(_tokens(doc.title)) for doc in ranked_documents]
    body_tokens = [Counter(_tokens(doc.text)) for doc in ranked_documents]
    rank = {}
    for word, weight in terms.items():
        frequency = sum(word in title or word in body for title, body in zip(title_tokens, body_tokens))
        inverse_frequency = math.log1p((len(ranked_documents) - frequency + 0.5) / (frequency + 0.5))
        for position, (title, body) in enumerate(zip(title_tokens, body_tokens)):
            if word in title or word in body:
                score = 3 * (word in title) + 0.85 * math.log1p(body[word])
                rank[position] = rank.get(position, 0) + weight * inverse_frequency * score

    ranked = sorted(rank, key=rank.get, reverse=True)
    selected = [
        ranked_documents[position] for position in ranked[:3]
        if rank[position] >= rank[ranked[0]] * 0.32
    ]
    if not selected:
        selected = [documents[0]]
        for kind in ("experience", "education", "project"):
            selected.extend([doc for doc in documents if doc.kind == kind][:1])
    return _format_context(selected)


def _format_context(documents):
    return "\n\n".join(f"{doc.title}\n{doc.text[:760]}" for doc in documents)[:3150]


def _mentioned_projects(documents, question):
    normalized = " " + " ".join(_WORD.findall(question.casefold())) + " "
    found = []
    for doc in documents:
        if doc.kind != "project":
            continue
        aliases = _PROJECT_ALIASES.get(doc.project, (" ".join(_WORD.findall(doc.title.casefold())),))
        if any(f" {alias} " in normalized for alias in aliases):
            found.append(doc)
    return found[:3]


def _project_context(projects, documents, terms):
    records = []
    for project in projects:
        records.append(f"{project.title}\n{project.text[:350]}")
        candidates = [doc for doc in documents if doc.project == project.project and doc.kind == "project-section"]
        scored = []
        for doc in candidates:
            title = set(_tokens(_SECTION_TERMS[doc.topic]))
            body = Counter(_tokens(doc.text))
            score = sum(weight * (2.5 * (word in title) + min(body[word], 3)) for word, weight in terms.items())
            scored.append((score, doc))
        scored.sort(key=lambda item: item[0], reverse=True)
        selected = [doc for score, doc in scored[:2] if score > 0]
        if not selected:
            selected = [doc for doc in candidates if doc.topic in {"architecture", "workflow"}]
        count = 2 if len(projects) == 1 else 1
        limit = 650 if len(projects) == 1 else 450
        records.extend(f"{doc.title}: {doc.text[:limit]}" for doc in selected[:count])
    return "\n\n".join(records)
