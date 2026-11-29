import re
import json
from django.test import TestCase, Client
from django.urls import reverse
from django.db import connection
from django.test.utils import CaptureQueriesContext

from accounts.models import (
    User, Institution, InstitutionProfile, StudentProfile, 
    RecruiterProfile, Company, FacultyProfile
)
from opportunities.models import Opportunity
from applications.models import Application
from credentials.models import Credential
from skills.models import Skill, StudentSkill, Assessment, AssessmentAttempt
from analytics.views import sanitize_csv_cell, DEFAULT_INSTITUTION_BENCHMARK_CGPA


class InstitutionWorkspaceTests(TestCase):
    def setUp(self):
        self.client = Client()

        # Institution A
        self.inst_a = Institution.objects.create(
            name="Delhi Institute of Advanced Technology",
            code="DIAT-DELHI",
            city="New Delhi",
            state="Delhi",
            contact_email="placement@diat.edu.in",
            is_verified=True
        )
        self.inst_a_user = User.objects.create_user(
            username="inst_a_officer",
            email="placement.head@diat.edu.in",
            password="StrongPassword123!",
            role=User.Role.INSTITUTION,
            first_name="Amitabh",
            last_name="Saxena"
        )
        self.inst_a_profile = InstitutionProfile.objects.create(
            user=self.inst_a_user,
            institution=self.inst_a,
            designation="Head - Training & Placement Directorate",
            office_contact="T&P Block, Suite 101"
        )

        # Faculty Member of Institution A (for role-based permission segregation testing)
        self.faculty_user = User.objects.create_user(
            username="prof_sharma",
            email="faculty.sharma@diat.edu.in",
            password="StrongPassword123!",
            role=User.Role.FACULTY,
            first_name="Rajesh",
            last_name="Sharma"
        )
        self.faculty_profile = FacultyProfile.objects.create(
            user=self.faculty_user,
            institution=self.inst_a,
            department="Computer Science & Engineering",
            designation="Professor & Department Chair"
        )

        # Institution B (for cross-tenant multi-institution isolation testing)
        self.inst_b = Institution.objects.create(
            name="Mumbai Polytechnic University",
            code="MPU-MUMBAI",
            city="Mumbai",
            state="Maharashtra",
            contact_email="careers@mpu.edu.in",
            is_verified=True
        )
        self.inst_b_user = User.objects.create_user(
            username="inst_b_officer",
            email="placement.head@mpu.edu.in",
            password="StrongPassword123!",
            role=User.Role.INSTITUTION,
            first_name="Sunita",
            last_name="Deshmukh"
        )
        self.inst_b_profile = InstitutionProfile.objects.create(
            user=self.inst_b_user,
            institution=self.inst_b,
            designation="Dean of Career Services",
            office_contact="Campus Center, Room 4"
        )

        # Recruiter & Corporate Partner
        self.company = Company.objects.create(
            name="Apex Dynamics Cloud",
            industry="Software Engineering",
            location="Bengaluru",
            website="https://apexdynamics.io",
            is_verified=True
        )
        self.recruiter_user = User.objects.create_user(
            username="apex_recruiter",
            email="recruiter@apexdynamics.io",
            password="StrongPassword123!",
            role=User.Role.RECRUITER,
            first_name="Vikram",
            last_name="Mehta"
        )
        self.recruiter_profile = RecruiterProfile.objects.create(
            user=self.recruiter_user,
            company=self.company,
            designation="Lead Campus Scout"
        )

        # Opportunity 1: Active campus recruitment drive (has campus applicants)
        self.opportunity_1 = Opportunity.objects.create(
            recruiter=self.recruiter_profile,
            company=self.company,
            title="Senior Platform Engineer (Campus 2026)",
            description="Developing high throughput distributed microservices.",
            location="Bengaluru",
            opportunity_type=Opportunity.OpportunityType.JOB,
            min_cgpa=7.0,
            allowed_degrees="B.Tech, M.Tech",
            allowed_batches="2026, 2027",
            stipend_amount=1800000.00,
            stipend_type=Opportunity.StipendType.LPA,
            deadline="2027-06-30",
            is_active=True
        )

        # Opportunity 2: General platform opportunity (No campus applications submitted yet)
        self.opportunity_2 = Opportunity.objects.create(
            recruiter=self.recruiter_profile,
            company=self.company,
            title="General Cloud DevOps Intern",
            description="Global platform internship opening.",
            location="Remote",
            opportunity_type=Opportunity.OpportunityType.INTERNSHIP,
            min_cgpa=6.5,
            allowed_degrees="B.Tech, BCA, MCA",
            allowed_batches="2026, 2027",
            stipend_amount=35000.00,
            stipend_type=Opportunity.StipendType.MONTHLY,
            deadline="2027-08-30",
            is_active=True
        )

        # Student A1 (Inst A, CSE, Placed, CGPA 8.8, Class of 2026)
        self.student_a1_user = User.objects.create_user(
            username="student_a1",
            email="rahul.verma@diat.edu.in",
            password="StrongPassword123!",
            role=User.Role.STUDENT,
            first_name="Rahul",
            last_name="Verma"
        )
        self.student_a1 = StudentProfile.objects.create(
            user=self.student_a1_user,
            institution=self.inst_a,
            degree=StudentProfile.Degree.BTECH,
            branch=StudentProfile.Branch.CSE,
            current_year=4,
            graduation_year=2026,
            cgpa=8.8,
            roll_number="DIAT-CSE-2026-001",
            is_placed=True,
            resume_headline="Backend Cloud Architect",
            bio="Passionate distributed systems engineer.",
            is_portfolio_public=True
        )

        # Student A2 (Inst A, ECE, Unplaced, CGPA 5.4, Below Indicative Benchmark)
        self.student_a2_user = User.objects.create_user(
            username="student_a2",
            email="priya.sharma@diat.edu.in",
            password="StrongPassword123!",
            role=User.Role.STUDENT,
            first_name="Priya",
            last_name="Sharma"
        )
        self.student_a2 = StudentProfile.objects.create(
            user=self.student_a2_user,
            institution=self.inst_a,
            degree=StudentProfile.Degree.BTECH,
            branch=StudentProfile.Branch.ECE,
            current_year=4,
            graduation_year=2026,
            cgpa=5.4,
            roll_number="DIAT-ECE-2026-042",
            is_placed=False,
            resume_headline="Embedded Systems Enthusiast",
            bio="Hardware & IoT developer.",
            is_portfolio_public=True
        )

        # Student B1 (Inst B, CSE, CGPA 9.2 - Belongs strictly to Institution B)
        self.student_b1_user = User.objects.create_user(
            username="student_b1",
            email="rohit.patil@mpu.edu.in",
            password="StrongPassword123!",
            role=User.Role.STUDENT,
            first_name="Rohit",
            last_name="Patil"
        )
        self.student_b1 = StudentProfile.objects.create(
            user=self.student_b1_user,
            institution=self.inst_b,
            degree=StudentProfile.Degree.BTECH,
            branch=StudentProfile.Branch.CSE,
            current_year=4,
            graduation_year=2026,
            cgpa=9.2,
            roll_number="MPU-CSE-2026-099",
            is_placed=False,
            resume_headline="Machine Learning Researcher",
            is_portfolio_public=True
        )

        # Applications
        # Student A1 applied to Opportunity 1 (Accepted)
        self.app_a1_opp1 = Application.objects.create(
            student=self.student_a1,
            opportunity=self.opportunity_1,
            status=Application.Status.ACCEPTED
        )
        # Student A2 applied to Opportunity 1 (In Review)
        self.app_a2_opp1 = Application.objects.create(
            student=self.student_a2,
            opportunity=self.opportunity_1,
            status=Application.Status.APPLIED
        )
        # Student B1 applied to Opportunity 1
        self.app_b1_opp1 = Application.objects.create(
            student=self.student_b1,
            opportunity=self.opportunity_1,
            status=Application.Status.APPLIED
        )

        # Skills & Credentials
        self.skill_python = Skill.objects.create(name="Python", category="Backend")
        StudentSkill.objects.create(
            student=self.student_a1,
            skill=self.skill_python,
            proficiency_level=5,
            verified_by_institution=True
        )
        self.cred_a1 = Credential.objects.create(
            student=self.student_a1,
            title="AWS Certified Solutions Architect",
            issuing_organization="Amazon Web Services",
            issue_date="2026-01-15",
            institution=self.inst_a,
            status=Credential.Status.VERIFIED
        )
        self.cred_a2 = Credential.objects.create(
            student=self.student_a2,
            title="IoT Micro-Certification",
            issuing_organization="Embedded Academy",
            issue_date="2026-02-10",
            institution=self.inst_a,
            status=Credential.Status.PENDING
        )

    # -------------------------------------------------------------------------
    # 1. Indicative Benchmark & Configurable Academic Eligibility
    # -------------------------------------------------------------------------
    def test_indicative_benchmark_and_configurable_eligibility(self):
        """Student readiness distinguishes indicative institutional benchmark from recruiter cutoffs."""
        # Indicative benchmark default (6.0)
        self.assertTrue(self.student_a1.meets_indicative_benchmark())
        self.assertFalse(self.student_a2.meets_indicative_benchmark())

        # Configurable benchmark (e.g. relaxed to 5.0 or elevated to 7.5)
        self.assertTrue(self.student_a2.meets_indicative_benchmark(benchmark=5.0))
        self.assertFalse(self.student_a1.meets_indicative_benchmark(benchmark=9.0))

        # None CGPA safely handled as False
        student_no_cgpa = StudentProfile(cgpa=None)
        self.assertFalse(student_no_cgpa.meets_indicative_benchmark())

    def test_opportunity_specific_academic_eligibility(self):
        """Recruiter opportunity rules evaluate academic criteria dynamically."""
        # Student A1 (CGPA 8.8, B.Tech, 2026) meets Opportunity 1 criteria (min 7.0, B.Tech/M.Tech, 2026/2027)
        is_eligible, reasons = self.opportunity_1.check_student_eligibility(self.student_a1)
        self.assertTrue(is_eligible)
        self.assertEqual(len(reasons), 0)

        # Student A2 (CGPA 5.4) fails Opportunity 1's recruiter cutoff of 7.0
        is_eligible_a2, reasons_a2 = self.opportunity_1.check_student_eligibility(self.student_a2)
        self.assertFalse(is_eligible_a2)
        self.assertTrue(any("below recruiter requirement of 7.0" in r for r in reasons_a2))

        # Test degree requirement mismatch
        student_mca = StudentProfile(degree="MCA", cgpa=8.5, graduation_year=2026)
        is_eligible_mca, reasons_mca = self.opportunity_1.check_student_eligibility(student_mca)
        self.assertFalse(is_eligible_mca)
        self.assertTrue(any("not in accepted degrees" in r for r in reasons_mca))

        # Test batch year mismatch
        student_old_batch = StudentProfile(degree=StudentProfile.Degree.BTECH, cgpa=8.5, graduation_year=2024)
        is_eligible_batch, reasons_batch = self.opportunity_1.check_student_eligibility(student_old_batch)
        self.assertFalse(is_eligible_batch)
        self.assertTrue(any("not in accepted batches" in r for r in reasons_batch))

    # -------------------------------------------------------------------------
    # 2. Campus Drives vs General Platform Opportunities
    # -------------------------------------------------------------------------
    def test_campus_drives_scoping_and_general_opportunities(self):
        """Distinguishes active campus drives from general platform opportunity pool."""
        self.client.force_login(self.inst_a_user)
        response = self.client.get(reverse('analytics:placement_drives'))
        self.assertEqual(response.status_code, 200)

        # Total drives is 2, but only 1 is campus engaged (has applicants from Inst A)
        self.assertEqual(response.context['total_drives'], 2)
        self.assertEqual(response.context['campus_engaged_count'], 1)

        # Filter by drive_type = campus
        resp_campus = self.client.get(reverse('analytics:placement_drives'), {'drive_type': 'campus'})
        drives_campus = resp_campus.context['drives']
        self.assertEqual(len(drives_campus), 1)
        self.assertEqual(drives_campus[0]['opportunity'], self.opportunity_1)
        self.assertTrue(drives_campus[0]['is_campus_engaged'])

        # Filter by drive_type = open (pool without campus applications)
        resp_open = self.client.get(reverse('analytics:placement_drives'), {'drive_type': 'open'})
        drives_open = resp_open.context['drives']
        self.assertEqual(len(drives_open), 1)
        self.assertEqual(drives_open[0]['opportunity'], self.opportunity_2)
        self.assertFalse(drives_open[0]['is_campus_engaged'])

    # -------------------------------------------------------------------------
    # 3. Duplicate Applications & Multiple Offers Placed Student Counting
    # -------------------------------------------------------------------------
    def test_duplicate_applications_and_multiple_offers_no_double_counting(self):
        """One student receiving multiple offers is counted as 1 unique placed student."""
        # Student A1 also applies to Opportunity 2 and gets ACCEPTED (now has 2 accepted offers!)
        Application.objects.create(
            student=self.student_a1,
            opportunity=self.opportunity_2,
            status=Application.Status.ACCEPTED
        )

        self.client.force_login(self.inst_a_user)
        response = self.client.get(reverse('analytics:institution_dashboard'))
        self.assertEqual(response.status_code, 200)

        # Total applications from Inst A: 3 (A1 has 2, A2 has 1)
        self.assertEqual(response.context['total_applications'], 3)
        # Unique applicants: 2 (A1 and A2)
        self.assertEqual(response.context['unique_applicants'], 2)
        # Total accepted offers: 2 (both accepted for A1)
        self.assertEqual(response.context['offers_count'], 2)
        # Unique placed students: strictly 1 (A1 is not double-counted!)
        self.assertEqual(response.context['placed_students'], 1)
        # Placement percentage: 1 / 2 = 50.0%
        self.assertEqual(response.context['placement_percentage'], 50.0)

    # -------------------------------------------------------------------------
    # 4. Placement Funnel Progression vs Active Pipeline
    # -------------------------------------------------------------------------
    def test_placement_funnel_calculations(self):
        """Funnel conversion values follow progressive gate logic."""
        self.client.force_login(self.inst_a_user)
        response = self.client.get(reverse('analytics:institution_dashboard'))
        self.assertEqual(response.status_code, 200)

        # Funnel data in chart JSON must be progressive: Total Applied >= Shortlisted/Beyond >= Interview/Beyond >= Accepted
        chart_data = json.loads(response.context['chart_data_json'])
        funnel_data = chart_data['funnel_data']
        # Stage 0: Applied (2), Stage 1: Shortlisted/Beyond (1), Stage 2: Interview/Beyond (1), Stage 3: Accepted (1)
        self.assertGreaterEqual(funnel_data[0], funnel_data[1])
        self.assertGreaterEqual(funnel_data[1], funnel_data[2])
        self.assertGreaterEqual(funnel_data[2], funnel_data[3])

    # -------------------------------------------------------------------------
    # 5. Role-Based Permissions: Placement Officer vs Faculty Segregation
    # -------------------------------------------------------------------------
    def test_faculty_vs_placement_officer_permission_matrix(self):
        """Faculty cannot access placement administration, export CSVs, or download resumes."""
        # Login as faculty member
        self.client.force_login(self.faculty_user)

        # 1. Faculty CAN view institution dashboard (read-only department analytics)
        resp_dash = self.client.get(reverse('analytics:institution_dashboard'))
        self.assertEqual(resp_dash.status_code, 200)
        self.assertFalse(resp_dash.context['is_placement_officer'])

        # 2. Faculty CAN view student directory
        resp_dir = self.client.get(reverse('analytics:student_directory'))
        self.assertEqual(resp_dir.status_code, 200)

        # 3. Faculty CAN view student detail, but cannot download resume
        url_detail = reverse('analytics:institution_student_detail', kwargs={'pk': self.student_a1.pk})
        resp_detail = self.client.get(url_detail)
        self.assertEqual(resp_detail.status_code, 200)
        self.assertFalse(resp_detail.context['can_download_resume'])

        # 4. Faculty is BLOCKED (403 Forbidden) from CSV placement exports
        resp_export = self.client.get(reverse('analytics:export_placement_csv'))
        self.assertEqual(resp_export.status_code, 403)

        # 5. Faculty is BLOCKED (403 Forbidden) from candidate application tracker
        resp_apps = self.client.get(reverse('analytics:placement_applications'))
        self.assertEqual(resp_apps.status_code, 403)

        # 6. Faculty is BLOCKED (403 Forbidden) from direct resume download endpoint
        resp_resume = self.client.get(reverse('accounts:serve_resume', kwargs={'username': self.student_a1_user.username}))
        self.assertEqual(resp_resume.status_code, 403)

        # Now login as placement officer: has full access to all endpoints
        self.client.force_login(self.inst_a_user)
        self.assertEqual(self.client.get(reverse('analytics:export_placement_csv')).status_code, 200)
        self.assertEqual(self.client.get(reverse('analytics:placement_applications')).status_code, 200)

    # -------------------------------------------------------------------------
    # 6. Cross-Tenant Multi-Institution Isolation
    # -------------------------------------------------------------------------
    def test_cross_institution_isolation(self):
        """Cross-institution directory scoping and 404 on foreign student access."""
        self.client.force_login(self.inst_a_user)

        # Directory sees only Inst A students
        resp_dir = self.client.get(reverse('analytics:student_directory'))
        students = list(resp_dir.context['page_obj'])
        self.assertIn(self.student_a1, students)
        self.assertNotIn(self.student_b1, students)

        # Accessing student of another institution returns 404
        url_foreign = reverse('analytics:institution_student_detail', kwargs={'pk': self.student_b1.pk})
        self.assertEqual(self.client.get(url_foreign).status_code, 404)

    # -------------------------------------------------------------------------
    # 7. CSV Formula Injection Security Edge Cases
    # -------------------------------------------------------------------------
    def test_csv_formula_injection_comprehensive_edge_cases(self):
        """Neutralizes formula triggers while strictly preserving legitimate numeric values."""
        # 1. Genuine numbers are preserved cleanly
        self.assertEqual(sanitize_csv_cell(-5), -5)
        self.assertEqual(sanitize_csv_cell("-5"), "-5")
        self.assertEqual(sanitize_csv_cell("-12.50"), "-12.50")
        self.assertEqual(sanitize_csv_cell(42), 42)
        self.assertEqual(sanitize_csv_cell("42"), "42")
        self.assertEqual(sanitize_csv_cell(0), 0)
        self.assertEqual(sanitize_csv_cell("+91"), "+91")

        # 2. Formula triggers starting with =, +, -, @
        self.assertEqual(sanitize_csv_cell("=1+1"), "'=1+1")
        self.assertEqual(sanitize_csv_cell("+cmd|' /C calc'!A0"), "'+cmd|' /C calc'!A0")
        self.assertEqual(sanitize_csv_cell("-5+2"), "'-5+2")
        self.assertEqual(sanitize_csv_cell("@SUM(A1:A10)"), "'@SUM(A1:A10)")

        # 3. Leading spaces followed by formula characters
        self.assertEqual(sanitize_csv_cell("  =1+1"), "'  =1+1")
        self.assertEqual(sanitize_csv_cell("   @SUM(1,2)"), "'   @SUM(1,2)")

        # 4. Tabs and carriage returns
        self.assertEqual(sanitize_csv_cell("\t=1+1"), "'\t=1+1")
        self.assertEqual(sanitize_csv_cell("\r=cmd"), "'\r=cmd")

        # 5. Multiline newline-embedded formula injection
        multiline_payload = "Normal Text\n=cmd|' /C calc'!A0"
        sanitized_multiline = sanitize_csv_cell(multiline_payload)
        self.assertIn("\n'=cmd", sanitized_multiline)

        # 6. Null bytes and zero-width characters stripped
        self.assertEqual(sanitize_csv_cell("\x00=cmd"), "'=cmd")
        self.assertEqual(sanitize_csv_cell("\ufeff=cmd"), "'=cmd")

        # 7. Clean text untouched
        self.assertEqual(sanitize_csv_cell("Rahul Verma"), "Rahul Verma")
        self.assertEqual(sanitize_csv_cell(None), "")

    # -------------------------------------------------------------------------
    # 8. Institution Profile Administration & Validation
    # -------------------------------------------------------------------------
    def test_institution_profile_update_and_duplicate_rejection(self):
        """Updates campus details atomically and rejects duplicate institution names."""
        self.client.force_login(self.inst_a_user)
        url = reverse('accounts:profile_edit')

        # Successful update
        post_data = {
            'first_name': 'Amitabh',
            'last_name': 'Saxena',
            'phone': '+91 98765 11223',
            'institution_name': 'Delhi Institute of Advanced Technology & Research',
            'city': 'New Delhi',
            'state': 'Delhi',
            'website': 'https://diat-research.edu.in',
            'contact_email': 'placement@diat-research.edu.in',
            'designation': 'Director - Corporate Relations',
            'office_contact': 'Tower A, Floor 5'
        }
        resp = self.client.post(url, post_data)
        self.assertEqual(resp.status_code, 302)

        self.inst_a.refresh_from_db()
        self.assertEqual(self.inst_a.name, 'Delhi Institute of Advanced Technology & Research')

        # Rejection of duplicate institution name
        post_duplicate = post_data.copy()
        post_duplicate['institution_name'] = 'Mumbai Polytechnic University'  # Taken by inst_b
        resp_dup = self.client.post(url, post_duplicate)
        self.assertEqual(resp_dup.status_code, 200)
        self.assertFormError(
            resp_dup.context['form'],
            'institution_name',
            'An institution named "Mumbai Polytechnic University" is already registered on AIC.'
        )

    # -------------------------------------------------------------------------
    # 9. Query Performance & Zero N+1 Queries
    # -------------------------------------------------------------------------
    def test_query_performance_and_no_n_plus_one(self):
        """Student directory prefetching eliminates N+1 queries during profile scoring."""
        self.client.force_login(self.inst_a_user)
        url = reverse('analytics:student_directory')

        # Baseline request should run in a fixed, minimal number of queries regardless of student count
        with CaptureQueriesContext(connection) as ctx:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)

        # Number of queries should be bounded (user, institution, prefetch skills, credentials, projects, applications)
        # Should NOT increase with student count (no per-student COUNT(*) queries)
        self.assertLess(len(ctx.captured_queries), 25)
