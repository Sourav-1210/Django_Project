from django.test import TestCase
from django.utils import timezone
from accounts.models import User, StudentProfile, Institution, InstitutionProfile
from credentials.models import Credential

class CredentialSigningTests(TestCase):
    def setUp(self):
        self.institution = Institution.objects.create(name="NIT Trichy", code="NITT-01", city="Tiruchirappalli", state="Tamil Nadu")
        
        self.student_user = User.objects.create_user(username="stu_cred", email="c@test.com", password="pass", role=User.Role.STUDENT)
        self.student = StudentProfile.objects.create(user=self.student_user, institution=self.institution, cgpa=8.2)

        self.tpo_user = User.objects.create_user(username="tpo_test", email="tpo@test.com", password="pass", role=User.Role.INSTITUTION)
        self.tpo = InstitutionProfile.objects.create(user=self.tpo_user, institution=self.institution)

    def test_credential_submission_and_signing(self):
        cred = Credential.objects.create(
            student=self.student,
            institution=self.institution,
            title="Kubernetes Certified Administrator",
            issuing_organization="Linux Foundation",
            issue_date=timezone.now().date(),
            status=Credential.Status.PENDING
        )
        self.assertIsNone(cred.verification_token)

        # Generate signed token
        token = cred.generate_signed_token()
        self.assertIsNotNone(token)
        self.assertIn(":", token)
        cred.status = Credential.Status.VERIFIED
        cred.save()

        # Verify valid token
        verified = Credential.verify_token(token)
        self.assertIsNotNone(verified)
        self.assertEqual(verified.id, cred.id)

        # Test public verification view
        resp = self.client.get(f"/credentials/verify/{token}/")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "INSTITUTIONALLY VERIFIED")
        self.assertContains(resp, "Kubernetes Certified Administrator")

    def test_tampered_token_fails_gracefully(self):
        tampered_token = "999:tampered_signature_fake"
        verified = Credential.verify_token(tampered_token)
        self.assertIsNone(verified)

        resp = self.client.get(f"/credentials/verify/{tampered_token}/")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Invalid or Tampered Credential Token")
