from django.test import TestCase
from django.utils import timezone
from accounts.models import User, StudentProfile, Institution, Company, RecruiterProfile
from opportunities.models import Opportunity, OpportunitySkill
from applications.models import Application, InternshipProgressLog
from skills.models import Skill

class ApplicationWorkflowTests(TestCase):
    def setUp(self):
        self.institution = Institution.objects.create(name="IIT Test", code="IIT-T", city="Roorkee", state="Uttarakhand")
        self.company = Company.objects.create(name="MetaTech", industry="Software", location="Pune")

        self.student_user = User.objects.create_user(username="stu1", email="stu1@test.com", password="password123", role=User.Role.STUDENT)
        self.student = StudentProfile.objects.create(user=self.student_user, institution=self.institution, cgpa=8.0)

        self.recruiter_user = User.objects.create_user(username="rec1", email="rec1@test.com", password="password123", role=User.Role.RECRUITER)
        self.recruiter = RecruiterProfile.objects.create(user=self.recruiter_user, company=self.company)

        self.opp = Opportunity.objects.create(
            recruiter=self.recruiter,
            company=self.company,
            title="Software Trainee",
            location="Pune",
            deadline=timezone.now().date()
        )

    def test_apply_opportunity_successful(self):
        self.client.login(username="stu1", password="password123")
        resp = self.client.post(f"/applications/apply/{self.opp.id}/", {
            'cover_letter': "Excited to apply for this software trainee opening."
        })
        self.assertEqual(resp.status_code, 302)
        
        app = Application.objects.filter(student=self.student, opportunity=self.opp).first()
        self.assertIsNotNone(app)
        self.assertEqual(app.status, Application.Status.APPLIED)

    def test_duplicate_application_prevention(self):
        Application.objects.create(student=self.student, opportunity=self.opp)
        self.client.login(username="stu1", password="password123")
        
        # Second attempt should redirect with info message
        resp = self.client.get(f"/applications/apply/{self.opp.id}/")
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(Application.objects.filter(student=self.student, opportunity=self.opp).count(), 1)

    def test_recruiter_status_update(self):
        app = Application.objects.create(student=self.student, opportunity=self.opp, status=Application.Status.APPLIED)
        self.client.login(username="rec1", password="password123")

        resp = self.client.post(f"/applications/status/update/{app.id}/", {
            'status': Application.Status.SHORTLISTED,
            'recruiter_notes': 'Candidate exhibits strong coursework credentials.',
            'interview_details': 'Round 1 on Monday'
        })
        self.assertEqual(resp.status_code, 302)

        app.refresh_from_db()
        self.assertEqual(app.status, Application.Status.SHORTLISTED)
        self.assertEqual(app.recruiter_notes, 'Candidate exhibits strong coursework credentials.')

    def test_recruiter_pipeline_isolation(self):
        # Create second recruiter and application
        company_2 = Company.objects.create(name="Delta Services", industry="Cloud", location="Delhi")
        rec_user_2 = User.objects.create_user(username="rec2", email="rec2@delta.com", password="password123", role=User.Role.RECRUITER)
        rec_2 = RecruiterProfile.objects.create(user=rec_user_2, company=company_2)
        opp_2 = Opportunity.objects.create(recruiter=rec_2, company=company_2, title="Cloud Trainee", location="Delhi", deadline=timezone.now().date())

        app_1 = Application.objects.create(student=self.student, opportunity=self.opp, status=Application.Status.APPLIED)
        app_2 = Application.objects.create(student=self.student, opportunity=opp_2, status=Application.Status.INTERVIEW)

        # Log in as Recruiter 1
        self.client.login(username="rec1", password="password123")
        resp = self.client.get('/applications/recruiter/pipeline/')
        self.assertEqual(resp.status_code, 200)

        # Recruiter 1 sees their application, not Recruiter 2's
        self.assertContains(resp, "Software Trainee")
        self.assertNotContains(resp, "Cloud Trainee")

        # Recruiter 1 cannot update Recruiter 2's application
        resp_update = self.client.post(f"/applications/status/update/{app_2.id}/", {
            'status': Application.Status.REJECTED
        })
        self.assertEqual(resp_update.status_code, 404)
        app_2.refresh_from_db()
        self.assertEqual(app_2.status, Application.Status.INTERVIEW)

    def test_invalid_and_unauthorized_status_transitions(self):
        app = Application.objects.create(student=self.student, opportunity=self.opp, status=Application.Status.APPLIED)
        self.client.login(username="rec1", password="password123")

        # 1. Invalid status string rejected
        resp_invalid = self.client.post(f"/applications/status/update/{app.id}/", {
            'status': 'HIRED_INVALID_STATUS'
        })
        self.assertEqual(resp_invalid.status_code, 302)
        app.refresh_from_db()
        self.assertEqual(app.status, Application.Status.APPLIED)

        # 2. Unauthorized forward jump: APPLIED directly to ACCEPTED (skipping screening/interview)
        resp_jump = self.client.post(f"/applications/status/update/{app.id}/", {
            'status': Application.Status.ACCEPTED
        })
        self.assertEqual(resp_jump.status_code, 302)
        app.refresh_from_db()
        self.assertEqual(app.status, Application.Status.APPLIED)

        # 3. Legitimate progression: APPLIED -> UNDER_REVIEW -> SHORTLISTED -> ACCEPTED
        self.client.post(f"/applications/status/update/{app.id}/", {'status': Application.Status.UNDER_REVIEW})
        app.refresh_from_db()
        self.assertEqual(app.status, Application.Status.UNDER_REVIEW)

        self.client.post(f"/applications/status/update/{app.id}/", {'status': Application.Status.SHORTLISTED})
        app.refresh_from_db()
        self.assertEqual(app.status, Application.Status.SHORTLISTED)

        self.client.post(f"/applications/status/update/{app.id}/", {'status': Application.Status.ACCEPTED})
        app.refresh_from_db()
        self.assertEqual(app.status, Application.Status.ACCEPTED)

        # 4. Moving backwards from ACCEPTED to APPLIED or REJECTED is rejected
        resp_back = self.client.post(f"/applications/status/update/{app.id}/", {
            'status': Application.Status.APPLIED
        })
        self.assertEqual(resp_back.status_code, 302)
        app.refresh_from_db()
        self.assertEqual(app.status, Application.Status.ACCEPTED)

        # 5. Application in REJECTED state cannot be arbitrarily reopened
        user_2 = User.objects.create_user(username="stu2_reject", password="password123", role=User.Role.STUDENT)
        student_2 = StudentProfile.objects.create(user=user_2, institution=self.institution)
        app2 = Application.objects.create(student=student_2, opportunity=self.opp, status=Application.Status.REJECTED)
        resp_reopen = self.client.post(f"/applications/status/update/{app2.id}/", {
            'status': Application.Status.SHORTLISTED
        })
        self.assertEqual(resp_reopen.status_code, 302)
        app2.refresh_from_db()
        self.assertEqual(app2.status, Application.Status.REJECTED)

    def test_expired_opportunity_cannot_accept_applications(self):
        from datetime import timedelta
        # Create opportunity whose deadline has passed
        expired_opp = Opportunity.objects.create(
            recruiter=self.recruiter, company=self.company,
            title="Expired Opening", location="Pune",
            deadline=timezone.now().date() - timedelta(days=5),
            is_active=True
        )

        self.client.login(username="stu1", password="password123")

        # GET request redirects with warning
        resp_get = self.client.get(f"/applications/apply/{expired_opp.id}/")
        self.assertEqual(resp_get.status_code, 302)

        # POST submission is blocked
        resp_post = self.client.post(f"/applications/apply/{expired_opp.id}/", {
            'cover_letter': 'Trying to apply to expired role.'
        })
        self.assertEqual(resp_post.status_code, 302)

        # Ensure no application created
        self.assertFalse(Application.objects.filter(opportunity=expired_opp).exists())


