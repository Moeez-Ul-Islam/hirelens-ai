import io, tempfile, zipfile
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone
from datetime import timedelta
from rest_framework.test import APIClient
from core.models import ApiToken, Candidate, Membership, Workspace
from core.services.parsing import extract_text
from core.tests.test_scoring_parsing import RESUME_TEXT, make_docx_bytes
TEST_MEDIA=tempfile.mkdtemp(prefix="hirelens-security-media-")
@override_settings(MEDIA_ROOT=TEST_MEDIA, GROQ_API_KEY="", RATE_LIMIT_LOGIN_EMAIL_15MIN=3, RATE_LIMIT_LOGIN_IP_15MIN=100)
class SecurityTests(TestCase):
    def register(self,email="hr@example.com"):
        r=APIClient().post("/api/auth/register",{"email":email,"password":"Password123!","name":"HR","company_name":"Acme"},format="json")
        self.assertEqual(r.status_code,201,r.content); return r.data
    def test_logout_revokes_and_expired_token_rejected(self):
        data=self.register(); c=APIClient(); c.credentials(HTTP_AUTHORIZATION=f"Token {data['token']}")
        self.assertEqual(c.get("/api/auth/me").status_code,200)
        self.assertEqual(c.post("/api/auth/logout",{},format="json").status_code,200)
        self.assertEqual(c.get("/api/auth/me").status_code,401)
        data2=self.register("two@example.com"); ApiToken.objects.all().update(expires_at=timezone.now()-timedelta(seconds=1))
        c2=APIClient(); c2.credentials(HTTP_AUTHORIZATION=f"Token {data2['token']}")
        self.assertEqual(c2.get("/api/auth/me").status_code,401)
    def test_login_rate_limit_and_weak_password_and_enumeration(self):
        self.register()
        for _ in range(3):
            self.assertEqual(APIClient().post("/api/auth/login",{"email":"hr@example.com","password":"wrong-password"},format="json").status_code,400)
        self.assertEqual(APIClient().post("/api/auth/login",{"email":"hr@example.com","password":"wrong-password"},format="json").status_code,429)
        weak=APIClient().post("/api/auth/register",{"email":"weak@example.com","password":"password123","name":"W","company_name":"W"},format="json")
        self.assertEqual(weak.status_code,400)
        dup=APIClient().post("/api/auth/register",{"email":"hr@example.com","password":"Password123!","name":"HR","company_name":"Acme"},format="json")
        self.assertNotIn("already exists",str(dup.data).lower())
    def test_member_cannot_delete_or_rotate_secret(self):
        data=self.register(); workspace=Workspace.objects.get(pk=data["workspace"]["id"])
        user=get_user_model().objects.create_user(username="member@example.com",email="member@example.com",password="Password123!")
        Membership.objects.create(workspace=workspace,user=user,role=Membership.Role.MEMBER)
        login=APIClient().post("/api/auth/login",{"email":"member@example.com","password":"Password123!"},format="json")
        c=APIClient(); c.credentials(HTTP_AUTHORIZATION=f"Token {login.data['token']}")
        candidate=Candidate.objects.create(workspace=workspace,name="Candidate")
        self.assertEqual(c.delete(f"/api/candidates/{candidate.pk}/").status_code,404)
        self.assertEqual(c.post("/api/settings",{"rotate_inbound_secret":True},format="json").status_code,404)
        self.assertNotIn("inbound_email",c.get("/api/settings").data)
    def test_docx_zip_bomb_rejected(self):
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w",compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("word/document.xml","<x>"+"A"*3000000+"</x>")
        text,status,error=extract_text("resume.docx",buf.getvalue())
        self.assertEqual(status,"failed"); self.assertIn("safety limit",error)
    def test_admin_disabled_by_default_in_tests(self):
        self.assertIn(APIClient().get("/admin/").status_code,(302,404))
