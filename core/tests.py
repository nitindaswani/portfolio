import json
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import httpx
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, SimpleTestCase, TestCase, override_settings
from fastapi.testclient import TestClient
from PIL import Image

from assistant_service.app import app, scoped_reply
from assistant_service.limits import Admission, ProviderBudget
from assistant_service.protocol import OUT_OF_SCOPE, UNKNOWN
from core.forms import ProjectArtworkField
from core.models import Project
from core.retrieval import retrieve_context

QUESTION = {"query": "How does VisionVote work?"}


class PortfolioTests(TestCase):
    fixtures = ["portfolio"]

    def setUp(self):
        cache.clear()

    def test_projects_search_category_detail_and_empty_state(self):
        index = self.client.get("/")
        self.assertContains(index, "Nitin")
        self.assertContains(index, "VisionVote")
        self.assertContains(self.client.get("/projects/", {"q": "django storefront"}), "Sheesho")
        self.assertNotContains(self.client.get("/projects/", {"q": "django storefront"}), "VisionVote")
        filtered = self.client.get("/projects/", {"category": "AI / CV"})
        self.assertContains(filtered, "Face Recognition System")
        self.assertNotContains(filtered, "Sheesho")
        self.assertContains(self.client.get("/projects/", {"q": "nothingmatches"}), "No projects match")
        self.assertContains(self.client.get("/projects/visionvote/"), "https://github.com/nitindaswani/VisionVote")
        case = self.client.get("/projects/face-recognition/")
        self.assertContains(case, "Coming soon")
        Project.objects.filter(slug="face-recognition").update(github_link="https://github.com/nitindaswani/demo")
        self.assertContains(self.client.get("/projects/face-recognition/"), "https://github.com/nitindaswani/demo")
        self.assertEqual(Project.objects.count(), 4)
        self.assertContains(index, "Face Recognition System")
        self.assertContains(self.client.get("/about/"), "LangGraph")

    def test_retrieval_prioritizes_project_facts_and_bounds_context(self):
        facts = retrieve_context("How does VisionVote verify voters?")
        self.assertTrue(facts.startswith("VisionVote\n"))
        self.assertIn("OTP", facts)
        self.assertNotIn("Sheesho", facts)
        self.assertLess(len(facts), 3200)
        self.assertIn("Sheesho", retrieve_context("How does it work?", ["What is Sheesho?"]))
        pipeline = retrieve_context("What is the architecture of the Face Recognition System?")
        self.assertIn("LBPH", pipeline)
        self.assertIn("Haar cascade", pipeline)
        self.assertNotIn("VisionVote\n", pipeline)
        self.assertContains(self.client.get("/projects/face-recognition/"), "How it works")
        self.assertContains(self.client.get("/projects/ask-nitin/"), "Trade-offs")

    def test_all_public_pages_and_admin(self):
        for path in ("/about/", "/contact/", "/ask/", "/terminal/"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)
        resume = self.client.get("/resume/")
        self.assertIn("inline", resume["Content-Disposition"])
        self.assertEqual(resume["Content-Type"], "application/pdf")
        self.assertEqual(resume.content, Path("static/files/Nitin_Daswani_Resume.pdf").read_bytes())
        self.assertContains(self.client.get("/"), 'href="/resume/" target="_blank"')
        contact = self.client.get("/contact/")
        self.assertContains(contact, "tel:+917339714141")
        self.assertContains(contact, "https://wa.me/917339714141")
        user = get_user_model().objects.create_superuser("studio-test", password="fixture-test-only")
        self.client.force_login(user)
        self.assertContains(self.client.get("/admin/"), "Portfolio studio")
        edit = self.client.get("/admin/core/project/16/change/")
        self.assertContains(edit, "GitHub repository URL")
        self.assertContains(edit, "Case study")

    @override_settings(FORMSPREE_FORM_ID="example123")
    def test_contact_validation_and_outcomes(self):
        payload = {"name": "Test", "email": "reader@example.com", "message": "A test message."}
        with patch("core.views.httpx.post") as send:
            self.assertContains(self.client.post("/contact/", {**payload, "email": "bad"}), "Enter a valid email")
            send.assert_not_called()
            send.side_effect = httpx.ReadTimeout("test")
            self.assertContains(self.client.post("/contact/", payload), "could not be sent")
            send.side_effect = None
            send.return_value = httpx.Response(200, request=httpx.Request("POST", "https://example.com"))
            self.assertContains(self.client.post("/contact/", payload, follow=True), "Your message was sent.")

    def test_csrf_validation_and_unconfigured_assistant(self):
        self.assertEqual(Client(enforce_csrf_checks=True).post("/api/ask/", QUESTION, content_type="application/json").status_code, 403)
        self.assertEqual(self.client.post("/api/ask/", {"query": "a" * 601}, content_type="application/json").status_code, 400)
        self.assertEqual(self.client.post("/api/ask/", {"query": "a" * 34000}, content_type="application/json").status_code, 413)
        with override_settings(ASK_NITIN_URL="", ASK_NITIN_TOKEN=""):
            self.assertEqual(self.client.post("/api/ask/", QUESTION, content_type="application/json").status_code, 503)
            response = self.client.post("/ask/", {"question": QUESTION["query"]})
            self.assertContains(response, "temporarily unavailable")

    @override_settings(ASK_NITIN_URL="http://assistant.test/internal/ask/", ASK_NITIN_TOKEN="unit-token")
    async def test_django_stream_and_request_limit(self):
        async def send(request):
            payload = json.loads(request.content)
            self.assertEqual(request.headers["X-Assistant-Token"], "unit-token")
            self.assertIn("VisionVote", payload["context"])
            return httpx.Response(200, headers={"Content-Type": "text/event-stream"}, content='data: {"text":"<b>text</b>"}\n\ndata: {"done":true}\n\n')

        real_client = httpx.AsyncClient
        with patch("core.assistant.httpx.AsyncClient", side_effect=lambda **kwargs: real_client(transport=httpx.MockTransport(send), **kwargs)):
            response = await self.async_client.post("/api/ask/", QUESTION, content_type="application/json")
            self.assertTrue(response.streaming)
            parts = [part async for part in response.streaming_content]
            self.assertIn(b"<b>text</b>", b"".join(parts))
            self.assertEqual(response["X-Accel-Buffering"], "no")
        with patch("core.assistant.retry_after", return_value=10):
            response = await self.async_client.post("/api/ask/", QUESTION, content_type="application/json")
            self.assertEqual(response.status_code, 429)
            self.assertEqual(response["Retry-After"], "10")

    @override_settings(ASK_NITIN_URL="http://assistant.test/internal/ask/", ASK_NITIN_TOKEN="test", ASK_VISITOR_LIMIT=1,
                       TRUSTED_PROXY_IPS=[], TRUST_RENDER_EDGE=False)
    async def test_forwarded_headers_cannot_reset_visitor_budget(self):
        first = await self.async_client.post("/api/ask/", QUESTION, content_type="application/json")
        self.assertTrue(first.streaming)
        second = await self.async_client.post(
            "/api/ask/", QUESTION, content_type="application/json",
            headers={"X-Real-IP": "192.0.2.75", "X-Forwarded-For": "192.0.2.75",
                     "CF-Connecting-IP": "192.0.2.75"},
        )
        self.assertEqual(second.status_code, 429)

    @override_settings(ASK_VISITOR_LIMIT=1, TRUSTED_PROXY_IPS=[], TRUST_RENDER_EDGE=True)
    async def test_render_rate_limits_each_edge_client(self):
        for visitor in ("192.0.2.75", "192.0.2.76"):
            response = await self.async_client.post(
                "/api/ask/", {"query": "What is the weather in Paris?"},
                content_type="application/json", headers={"CF-Connecting-IP": visitor},
            )
            self.assertTrue(response.streaming)
        repeated = await self.async_client.post(
            "/api/ask/", {"query": "What is the weather in Paris?"},
            content_type="application/json",
            headers={"CF-Connecting-IP": "192.0.2.75", "X-Forwarded-For": "192.0.2.77"},
        )
        self.assertEqual(repeated.status_code, 429)

    @override_settings(ASK_NITIN_URL="http://assistant.test/internal/ask/", ASK_NITIN_TOKEN="test")
    async def test_quota_and_upstream_metadata_are_safe(self):
        async def overload(request):
            return httpx.Response(429, headers={"Retry-After": "45"}, json={"detail": "internal-only"})

        real_client = httpx.AsyncClient
        with patch("core.assistant.httpx.AsyncClient", side_effect=lambda **kwargs: real_client(
            transport=httpx.MockTransport(overload), **kwargs,
        )):
            response = await self.async_client.post("/api/ask/", QUESTION, content_type="application/json")
            body = b"".join([part async for part in response.streaming_content])
        self.assertIn(b'"retry_after": 45', body)
        self.assertNotIn(b"internal-only", body)

    def test_public_background_retrieval(self):
        contact = retrieve_context("What is Nitin’s WhatsApp and LinkedIn?")
        self.assertIn("https://wa.me/917339714141", contact)
        self.assertIn("https://www.linkedin.com/in/nitin-daswani-771458339/", contact)
        self.assertIn("Manipal University Jaipur", retrieve_context("Where did Nitin study?"))
        self.assertIn("system design", retrieve_context("What is Nitin currently learning?"))
        self.assertIn("all-MiniLM-L6-v2", retrieve_context("Tell me about Nitin’s Semantic Search Engine."))
        self.assertEqual("", retrieve_context("What is the capital of France?"))

    async def test_off_topic_requests_decline_without_the_provider(self):
        with patch("core.assistant.httpx.AsyncClient") as upstream:
            response = await self.async_client.post(
                "/api/ask/", {"query": "Who is Albert Einstein?"}, content_type="application/json",
            )
            self.assertTrue(response.streaming)
            text = b"".join([part async for part in response.streaming_content]).decode()
            self.assertIn(OUT_OF_SCOPE, text)
            upstream.assert_not_called()

    def test_off_topic_form_fallback(self):
        response = self.client.post("/ask/", {"question": "What is the capital of France?"})
        self.assertContains(response, OUT_OF_SCOPE)


class AssistantServiceTests(SimpleTestCase):
    body = {"context": "VisionVote is a Django project.", "messages": [{"role": "user", "parts": ["What is VisionVote?"]}]}

    def test_internal_auth_and_missing_provider(self):
        with patch.dict("os.environ", {"ASK_NITIN_TOKEN": "test-token", "GEMINI_API_KEY": ""}):
            with TestClient(app) as client:
                denied = client.post("/internal/ask/", json=self.body)
                self.assertEqual(denied.status_code, 404)
                unavailable = client.post("/internal/ask/", json=self.body, headers={"X-Assistant-Token": "test-token"})
                self.assertEqual(unavailable.status_code, 503)

    def test_service_stream_and_fallback(self):
        async def answer(*args):
            yield "Django "
            yield "project."

        with patch.dict("os.environ", {"ASK_NITIN_TOKEN": "test-token", "GEMINI_API_KEY": "test-key"}):
            with TestClient(app) as client, patch("assistant_service.app.generate", side_effect=answer):
                headers = {"X-Assistant-Token": "test-token"}
                stream = client.post("/internal/ask/", json=self.body, headers=headers)
                self.assertIn('data: {"text": "Django "}', stream.text)
                self.assertIn('data: {"done": true}', stream.text)
                full = client.post("/internal/ask/?stream=false", json=self.body, headers=headers)
                self.assertEqual(full.json(), {"reply": "Django project."})

    def test_faq_repeat_skips_provider_and_budget(self):
        async def answer(*args):
            yield "Uses an email OTP."

        body = {**self.body, "messages": [{"role": "user", "parts": ["How does VisionVote verify voters?"]}]}
        with patch.dict("os.environ", {
            "ASK_NITIN_TOKEN": "test-token", "GEMINI_API_KEY": "test-key", "GEMINI_REQUESTS_PER_MINUTE": "1",
        }):
            with TestClient(app) as client, patch("assistant_service.app.generate", side_effect=answer) as gen:
                headers = {"X-Assistant-Token": "test-token"}
                first = client.post("/internal/ask/", json=body, headers=headers)
                cached = client.post("/internal/ask/", json=body, headers=headers)
                denied = client.post("/internal/ask/", json=self.body, headers=headers)
                self.assertEqual(first.text, cached.text)
                self.assertEqual(gen.call_count, 1)
                self.assertEqual(denied.status_code, 429)

    async def test_scope_marker_is_required_before_streaming_content(self):
        async def chunks(parts):
            for part in parts:
                yield part

        for pieces, expected in (
            (["ANS", "WER\nNitin builds ", "Django apps."], "Nitin builds Django apps."),
            (["OUT_OF_", "SCOPE\nDetails about someone else."], OUT_OF_SCOPE),
            (["UNKNOWN"], UNKNOWN),
            (["Unclassified reply\nArbitrary output"], UNKNOWN),
        ):
            with self.subTest(pieces=pieces):
                actual = "".join([part async for part in scoped_reply(chunks(pieces))])
                self.assertEqual(actual, expected)

    async def test_provider_budget_caps_parallel_requests_and_admission_releases(self):
        import asyncio

        budget = ProviderBudget(4, 20)
        results = await asyncio.gather(*(budget.reserve() for _ in range(20)))
        self.assertEqual(results.count(0), 4)
        admissions = Admission(1, 0, 1)
        async with admissions.enter() as admitted:
            self.assertTrue(admitted)
            async with admissions.enter() as duplicate:
                self.assertFalse(duplicate)
        async with admissions.enter() as admitted:
            self.assertTrue(admitted)


class ArtworkValidationTests(SimpleTestCase):
    def test_artwork_uses_supported_single_frame_formats(self):
        field = ProjectArtworkField()
        for format_name in ("PNG", "TIFF"):
            with self.subTest(format=format_name):
                data = BytesIO()
                Image.new("RGB", (12, 12)).save(data, format=format_name)
                upload = SimpleUploadedFile(f"sample.{format_name.lower()}", data.getvalue())
                if format_name == "PNG":
                    self.assertEqual(field.clean(upload).image.format, "PNG")
                else:
                    with self.assertRaises(ValidationError):
                        field.clean(upload)
