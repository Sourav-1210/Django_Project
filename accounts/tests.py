import io
import zipfile
from django.test import TestCase
from django.urls import reverse
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ValidationError
from accounts.models import (
    User, StudentProfile, Institution, Company,
    RecruiterProfile, FacultyProfile, InstitutionProfile,
    validate_resume_file
)
from accounts.services import calculate_student_profile_completion
from opportunities.models import Opportunity
from applications.models import Application

def make_valid_docx_bytes():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as zf:
        zf.writestr('[Content_Types].xml', '<?xml version="1.0" encoding="UTF-8"?><Types></Types>')
        zf.writestr('word/document.xml', '<?xml version="1.0" encoding="UTF-8"?><document></document>')
    return buf.getvalue()

VALID_PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"

class AccountsAuthTests(TestCase):
    def setUp(self):
        self.inst = Institution.objects.create(name="Delhi Tech", code="DT-99", city="Delhi", state="Delhi")

    def test_role_selection_page_accessible(self):
        resp = self.client.get(reverse('accounts:register_select'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Student")
        self.assertContains(resp, "Recruiter")
        self.assertContains(resp, "Faculty")
        self.assertContains(resp, "Institution")

    def test_student_registration_workflow(self):
        resp = self.client.post(reverse('accounts:register_student'), {
            'username': 'new_student',
            'email': 'new@test.com',
            'first_name': 'New',
            'last_name': 'Student',
            'phone': '9876543210',
            'password': 'password123',
            'confirm_password': 'password123',
            'institution': self.inst.id,
            'degree': StudentProfile.Degree.BTECH,
            'branch': StudentProfile.Branch.CSE,
            'current_year': 3,
            'cgpa': '8.25',
            'graduation_year': 2026,
        })
        self.assertEqual(resp.status_code, 302)
        self.assertRedirects(resp, reverse('accounts:student_dashboard'))

        user = User.objects.filter(username='new_student').first()
        self.assertIsNotNone(user)
        self.assertTrue(user.is_student)
        self.assertEqual(user.student_profile.degree, StudentProfile.Degree.BTECH)
        self.assertEqual(user.student_profile.institution, self.inst)

    def test_recruiter_registration_workflow(self):
        resp = self.client.post(reverse('accounts:register_recruiter'), {
            'username': 'new_recruiter',
            'email': 'recruiter@techcorp.com',
            'first_name': 'Vikram',
            'last_name': 'Talent',
            'phone': '9876543211',
            'password': 'password123',
            'confirm_password': 'password123',
            'company_name': 'Global Tech Solutions',
            'industry': 'Software & Cloud',
            'designation': 'Lead Talent Scout',
            'department': 'Talent Acquisition',
            'company_website': 'https://globaltech.example.com',
            'company_location': 'Bengaluru, Karnataka',
        })
        self.assertEqual(resp.status_code, 302)
        self.assertRedirects(resp, reverse('accounts:recruiter_dashboard'))

        user = User.objects.filter(username='new_recruiter').first()
        self.assertIsNotNone(user)
        self.assertTrue(user.is_recruiter)
        self.assertEqual(user.recruiter_profile.company.name, 'Global Tech Solutions')

    def test_faculty_registration_workflow(self):
        resp = self.client.post(reverse('accounts:register_faculty'), {
            'username': 'new_faculty',
            'email': 'prof.sharma@delhitech.edu',
            'first_name': 'Rajesh',
            'last_name': 'Sharma',
            'phone': '9876543212',
            'password': 'password123',
            'confirm_password': 'password123',
            'institution': self.inst.id,
            'department': 'Computer Science & Engineering',
            'designation': 'Professor',
            'specialization': 'Distributed Systems',
            'experience_years': 12,
        })
        self.assertEqual(resp.status_code, 302)
        self.assertRedirects(resp, reverse('accounts:faculty_dashboard'))

        user = User.objects.filter(username='new_faculty').first()
        self.assertIsNotNone(user)
        self.assertTrue(user.is_faculty)
        self.assertEqual(user.faculty_profile.institution, self.inst)
        self.assertEqual(user.faculty_profile.specialization, 'Distributed Systems')

    def test_institution_registration_workflow(self):
        resp = self.client.post(reverse('accounts:register_institution'), {
            'username': 'new_tpo',
            'email': 'tpo@mumbaitech.edu',
            'first_name': 'Anil',
            'last_name': 'Officer',
            'phone': '9876543213',
            'password': 'password123',
            'confirm_password': 'password123',
            'institution_name': 'Mumbai Institute of Technology',
            'college_code': 'MIT-MUM-01',
            'city': 'Mumbai',
            'state': 'Maharashtra',
            'designation': 'Head - Training & Placement Cell',
        })
        self.assertEqual(resp.status_code, 302)
        self.assertRedirects(resp, reverse('analytics:institution_dashboard'))

        user = User.objects.filter(username='new_tpo').first()
        self.assertIsNotNone(user)
        self.assertTrue(user.is_institution)
        self.assertEqual(user.institution_profile.institution.code, 'MIT-MUM-01')

    def test_valid_login_and_redirect(self):
        u = User.objects.create_user(username="test_login_user", password="password123", role=User.Role.STUDENT)
        StudentProfile.objects.create(user=u, institution=self.inst)
        resp = self.client.post(reverse('accounts:login'), {
            'username': 'test_login_user',
            'password': 'password123'
        })
        self.assertEqual(resp.status_code, 302)
        self.assertRedirects(resp, reverse('core:dashboard'), target_status_code=302)

    def test_invalid_login_feedback(self):
        resp = self.client.post(reverse('accounts:login'), {
            'username': 'non_existent_user',
            'password': 'wrongpassword'
        })
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Invalid username or password")

    def test_user_logout(self):
        User.objects.create_user(username="test_logout_user", password="password123", role=User.Role.STUDENT)
        self.client.login(username="test_logout_user", password="password123")
        resp = self.client.get(reverse('accounts:logout'))
        self.assertEqual(resp.status_code, 302)
        self.assertRedirects(resp, reverse('core:home'))

    def test_duplicate_username_validation(self):
        User.objects.create_user(username="existing_user", password="password123")
        resp = self.client.post(reverse('accounts:register_student'), {
            'username': 'existing_user',
            'email': 'unique@test.com',
            'first_name': 'Existing',
            'last_name': 'User',
            'password': 'password123',
            'confirm_password': 'password123',
            'degree': StudentProfile.Degree.BTECH,
            'branch': StudentProfile.Branch.CSE,
            'current_year': 2,
            'cgpa': '7.0',
            'graduation_year': 2026,
        })
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "A user with that username already exists.")

    def test_password_mismatch_validation(self):
        resp = self.client.post(reverse('accounts:register_student'), {
            'username': 'mismatch_user',
            'email': 'mismatch@test.com',
            'first_name': 'Mismatch',
            'last_name': 'User',
            'password': 'password123',
            'confirm_password': 'differentpassword',
            'degree': StudentProfile.Degree.BTECH,
            'branch': StudentProfile.Branch.CSE,
            'current_year': 2,
            'cgpa': '7.0',
            'graduation_year': 2026,
        })
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Passwords do not match.")

    def test_role_based_dashboard_redirection(self):
        u_stu = User.objects.create_user(username="stu_redir", password="pass", role=User.Role.STUDENT)
        StudentProfile.objects.create(user=u_stu, institution=self.inst)

        self.client.login(username="stu_redir", password="pass")
        resp = self.client.get('/dashboard/', follow=True)
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, 'accounts/student_dashboard.html')

    def test_public_portfolio_accessible(self):
        u_stu = User.objects.create_user(username="aarav_port", password="pass", role=User.Role.STUDENT, first_name="Aarav", last_name="S")
        StudentProfile.objects.create(user=u_stu, institution=self.inst, cgpa=9.1, is_portfolio_public=True, show_academic_scores=True)

        resp = self.client.get('/accounts/portfolio/aarav_port/')
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Aarav S")
        self.assertContains(resp, "9.1")

    def test_student_dashboard_authenticated_student_success(self):
        u_stu = User.objects.create_user(username="stu_dash", password="password123", role=User.Role.STUDENT, first_name="Aarav", last_name="Sharma")
        profile = StudentProfile.objects.create(
            user=u_stu,
            institution=self.inst,
            roll_number="DT-CSE-101",
            degree=StudentProfile.Degree.BTECH,
            branch=StudentProfile.Branch.CSE,
            cgpa=8.85
        )
        self.client.login(username="stu_dash", password="password123")
        resp = self.client.get(reverse('accounts:student_dashboard'))
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, 'accounts/student_dashboard.html')
        self.assertContains(resp, "Aarav Sharma")
        self.assertContains(resp, "DT-CSE-101")
        self.assertContains(resp, "Student Workspace")
        self.assertIn('profile_completion_pct', resp.context)
        self.assertIn('total_applied', resp.context)
        self.assertIn('total_shortlisted', resp.context)

    def test_student_dashboard_redirects_unauthenticated(self):
        resp = self.client.get(reverse('accounts:student_dashboard'))
        self.assertEqual(resp.status_code, 302)
        self.assertIn('/accounts/login/', resp.url)

    def test_student_dashboard_redirects_recruiter(self):
        u_rec = User.objects.create_user(username="rec_user", password="password123", role=User.Role.RECRUITER)
        company = Company.objects.create(name="TechCorp")
        RecruiterProfile.objects.create(user=u_rec, company=company)
        self.client.login(username="rec_user", password="password123")
        resp = self.client.get(reverse('accounts:student_dashboard'))
        self.assertEqual(resp.status_code, 302)
        self.assertRedirects(resp, reverse('core:dashboard'), target_status_code=302)

    def test_student_dashboard_data_isolation(self):
        u_a = User.objects.create_user(username="student_a", password="password123", role=User.Role.STUDENT, first_name="Student", last_name="A")
        StudentProfile.objects.create(user=u_a, institution=self.inst, roll_number="ROLL-A")
        
        u_b = User.objects.create_user(username="student_b", password="password123", role=User.Role.STUDENT, first_name="Student", last_name="B")
        StudentProfile.objects.create(user=u_b, institution=self.inst, roll_number="ROLL-B")

        self.client.login(username="student_a", password="password123")
        resp = self.client.get(reverse('accounts:student_dashboard'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "ROLL-A")
        self.assertNotContains(resp, "ROLL-B")

    def test_student_profile_edit_view_and_update(self):
        u = User.objects.create_user(username="prof_edit_stu", password="password123", role=User.Role.STUDENT, first_name="OrigFirst", last_name="OrigLast")
        profile = StudentProfile.objects.create(user=u, institution=self.inst, cgpa=7.50)
        self.client.login(username="prof_edit_stu", password="password123")
        
        # GET profile edit page
        resp = self.client.get(reverse('accounts:profile_edit'))
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, 'accounts/profile_edit_student.html')
        self.assertContains(resp, "Career Profile & Resume Management")

        # POST profile update
        update_data = {
            'first_name': 'UpdatedFirst',
            'last_name': 'UpdatedLast',
            'email': 'updated@student.edu',
            'phone': '+91 99999 88888',
            'degree': StudentProfile.Degree.BTECH,
            'branch': StudentProfile.Branch.CSE,
            'current_year': 4,
            'cgpa': '8.95',
            'graduation_year': 2026,
            'roll_number': 'ROLL-UPDATED-01',
            'bio': 'Passionate about distributed backend systems.',
            'resume_headline': 'Backend Engineer',
            'resume_summary': 'Proven skills in Django and database systems.',
            'github_url': 'https://github.com/updatedstudent',
            'linkedin_url': 'https://linkedin.com/in/updatedstudent',
            'portfolio_website': 'https://updatedstudent.dev',
        }
        post_resp = self.client.post(reverse('accounts:profile_edit'), update_data)
        self.assertEqual(post_resp.status_code, 302)
        
        # Verify persistence
        u.refresh_from_db()
        profile.refresh_from_db()
        self.assertEqual(u.first_name, 'UpdatedFirst')
        self.assertEqual(u.last_name, 'UpdatedLast')
        self.assertEqual(u.email, 'updated@student.edu')
        self.assertEqual(u.phone, '+91 99999 88888')
        self.assertEqual(profile.roll_number, 'ROLL-UPDATED-01')
        self.assertEqual(float(profile.cgpa), 8.95)
        self.assertEqual(profile.resume_headline, 'Backend Engineer')

    def test_profile_field_validation(self):
        u1 = User.objects.create_user(username="val_user_1", email="taken@test.com", password="password123", role=User.Role.STUDENT)
        u2 = User.objects.create_user(username="val_user_2", email="u2@test.com", password="password123", role=User.Role.STUDENT)
        StudentProfile.objects.create(user=u2, institution=self.inst)
        self.client.login(username="val_user_2", password="password123")

        # Try duplicate email
        resp = self.client.post(reverse('accounts:profile_edit'), {
            'first_name': 'User',
            'last_name': 'Two',
            'email': 'taken@test.com',
            'degree': StudentProfile.Degree.BTECH,
            'branch': StudentProfile.Branch.CSE,
            'current_year': 3,
            'cgpa': '8.00',
            'graduation_year': 2026,
        })
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "A user with this email address already exists.")

        # Try invalid CGPA > 10
        resp_cgpa = self.client.post(reverse('accounts:profile_edit'), {
            'first_name': 'User',
            'last_name': 'Two',
            'email': 'valid@test.com',
            'degree': StudentProfile.Degree.BTECH,
            'branch': StudentProfile.Branch.CSE,
            'current_year': 3,
            'cgpa': '11.50',
            'graduation_year': 2026,
        })
        self.assertEqual(resp_cgpa.status_code, 200)
        self.assertContains(resp_cgpa, "CGPA must be between 0.00 and 10.00.")

    def test_profile_completion_service(self):
        u = User.objects.create_user(username="empty_stu", password="password123", role=User.Role.STUDENT)
        prof = StudentProfile.objects.create(user=u, institution=self.inst, roll_number="", bio="", cgpa=0)
        
        # Initial empty state
        comp = calculate_student_profile_completion(prof)
        self.assertLess(comp['score'], 50)
        self.assertFalse(comp['is_complete'])
        self.assertTrue(len(comp['actionable_tips']) > 0)

        # Populate key profile items
        u.first_name = "Jane"
        u.last_name = "Doe"
        u.email = "jane@university.edu"
        u.phone = "9876543210"
        u.save()

        prof.roll_number = "ROLL-JANE-01"
        prof.cgpa = 9.25
        prof.bio = "Software Engineer"
        prof.resume_headline = "Lead Dev"
        prof.github_url = "https://github.com/jane"
        prof.linkedin_url = "https://linkedin.com/in/jane"
        prof.save()

        comp_after = calculate_student_profile_completion(prof)
        self.assertGreater(comp_after['score'], comp['score'])

    def test_resume_validation_and_upload(self):
        # 1. Valid PDF with proper signature and EOF marker
        valid_pdf = SimpleUploadedFile("resume.pdf", VALID_PDF_BYTES, content_type="application/pdf")
        validate_resume_file(valid_pdf)

        # 2. Valid DOCX with proper OPC ZIP structure
        valid_docx = SimpleUploadedFile("resume.docx", make_valid_docx_bytes(), content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        validate_resume_file(valid_docx)

        # 3. Spoofed extension: Executable with .pdf extension
        fake_exe_pdf = SimpleUploadedFile("malware.pdf", b"MZ\x90\x00\x03\x00\x00\x00fake pe", content_type="application/pdf")
        with self.assertRaises(ValidationError) as ctx:
            validate_resume_file(fake_exe_pdf)
        self.assertIn("Executable or script files are strictly prohibited", str(ctx.exception))

        # 4. Spoofed extension: Text file with .pdf extension (missing %PDF-)
        fake_text_pdf = SimpleUploadedFile("fake.pdf", b"Hello world, I am just text not a real pdf document.", content_type="application/pdf")
        with self.assertRaises(ValidationError) as ctx:
            validate_resume_file(fake_text_pdf)
        self.assertIn("Invalid PDF format", str(ctx.exception))

        # 5. Spoofed extension: Script with .docx extension
        fake_script_docx = SimpleUploadedFile("script.docx", b"#!/bin/bash\necho pwned\n", content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        with self.assertRaises(ValidationError) as ctx:
            validate_resume_file(fake_script_docx)
        self.assertIn("Executable or script files are strictly prohibited", str(ctx.exception))

        # 6. Malformed DOCX: ZIP archive missing word/document.xml
        bad_zip_buf = io.BytesIO()
        with zipfile.ZipFile(bad_zip_buf, 'w') as zf:
            zf.writestr('some_file.txt', 'random text')
        bad_docx = SimpleUploadedFile("bad.docx", bad_zip_buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        with self.assertRaises(ValidationError) as ctx:
            validate_resume_file(bad_docx)
        self.assertIn("missing [Content_Types].xml", str(ctx.exception))

        # 7. Empty upload (0 bytes)
        empty_pdf = SimpleUploadedFile("empty.pdf", b"", content_type="application/pdf")
        with self.assertRaises(ValidationError):
            validate_resume_file(empty_pdf)

        # 8. Oversized file (> 5MB)
        oversized_pdf = SimpleUploadedFile("huge.pdf", b"%PDF-1.4\n" + (b"0" * (6 * 1024 * 1024)) + b"\n%%EOF", content_type="application/pdf")
        with self.assertRaises(ValidationError):
            validate_resume_file(oversized_pdf)

    def test_private_storage_isolation(self):
        u_stu = User.objects.create_user(username="storage_stu", password="password123", role=User.Role.STUDENT, first_name="Dev", last_name="User")
        pdf_file = SimpleUploadedFile("safe_resume.pdf", VALID_PDF_BYTES, content_type="application/pdf")
        prof = StudentProfile.objects.create(user=u_stu, institution=self.inst, resume_file=pdf_file)

        # FileField.url must raise ValueError because base_url=None
        with self.assertRaises(ValueError):
            _ = prof.resume_file.url

        # Attempting to fetch directly through /media/ returns 404
        direct_url = f"/media/{prof.resume_file.name}"
        resp = self.client.get(direct_url)
        self.assertEqual(resp.status_code, 404)

    def test_private_resume_access_controls(self):
        u_stu = User.objects.create_user(username="res_student", password="password123", role=User.Role.STUDENT, first_name="Aarav", last_name="Verma")
        pdf_file = SimpleUploadedFile("aarav_resume.pdf", VALID_PDF_BYTES, content_type="application/pdf")
        prof_stu = StudentProfile.objects.create(user=u_stu, institution=self.inst, resume_file=pdf_file)

        # 1. Unauthenticated user redirected to login
        resp = self.client.get(reverse('accounts:serve_student_resume', kwargs={'username': 'res_student'}))
        self.assertEqual(resp.status_code, 302)

        # 2. Student downloading own resume
        self.client.login(username="res_student", password="password123")
        resp_own = self.client.get(reverse('accounts:serve_my_resume'))
        self.assertEqual(resp_own.status_code, 200)
        self.assertEqual(resp_own['content-type'], 'application/pdf')
        self.assertIn('attachment', resp_own['content-disposition'])
        self.assertEqual(resp_own['x-content-type-options'], 'nosniff')
        self.assertEqual(resp_own['cache-control'], 'private, no-cache, no-store, must-revalidate')

        # 3. Another student CANNOT access candidate's resume
        u_other = User.objects.create_user(username="other_student", password="password123", role=User.Role.STUDENT)
        StudentProfile.objects.create(user=u_other, institution=self.inst)
        self.client.login(username="other_student", password="password123")
        resp_other = self.client.get(reverse('accounts:serve_student_resume', kwargs={'username': 'res_student'}))
        self.assertEqual(resp_other.status_code, 403)

        # 4. Recruiter A (candidate applied) vs Recruiter B (candidate did NOT apply)
        u_rec_a = User.objects.create_user(username="rec_a", password="password123", role=User.Role.RECRUITER)
        comp_a = Company.objects.create(name="Company A")
        rec_prof_a = RecruiterProfile.objects.create(user=u_rec_a, company=comp_a)

        u_rec_b = User.objects.create_user(username="rec_b", password="password123", role=User.Role.RECRUITER)
        comp_b = Company.objects.create(name="Company B")
        rec_prof_b = RecruiterProfile.objects.create(user=u_rec_b, company=comp_b)

        from django.utils import timezone
        opp_a = Opportunity.objects.create(recruiter=rec_prof_a, company=comp_a, title="Dev A", deadline=timezone.now().date() + timezone.timedelta(days=30))
        opp_b = Opportunity.objects.create(recruiter=rec_prof_b, company=comp_b, title="Dev B", deadline=timezone.now().date() + timezone.timedelta(days=30))
        
        # Student applies ONLY to Opportunity A
        Application.objects.create(student=prof_stu, opportunity=opp_a)

        # Recruiter A can access
        self.client.login(username="rec_a", password="password123")
        resp_rec_a = self.client.get(reverse('accounts:serve_student_resume', kwargs={'username': 'res_student'}))
        self.assertEqual(resp_rec_a.status_code, 200)

        # Recruiter B CANNOT access (403 Forbidden)
        self.client.login(username="rec_b", password="password123")
        resp_rec_b = self.client.get(reverse('accounts:serve_student_resume', kwargs={'username': 'res_student'}))
        self.assertEqual(resp_rec_b.status_code, 403)

        # 5. Institutional Access: Same college vs Different college
        u_fac_same = User.objects.create_user(username="fac_same", password="password123", role=User.Role.INSTITUTION)
        InstitutionProfile.objects.create(user=u_fac_same, institution=self.inst)

        diff_inst = Institution.objects.create(name="Different College", code="DIFF-01", city="Mumbai", state="MH")
        u_fac_diff = User.objects.create_user(username="fac_diff", password="password123", role=User.Role.INSTITUTION)
        InstitutionProfile.objects.create(user=u_fac_diff, institution=diff_inst)

        self.client.login(username="fac_same", password="password123")
        self.assertEqual(self.client.get(reverse('accounts:serve_student_resume', kwargs={'username': 'res_student'})).status_code, 200)

        self.client.login(username="fac_diff", password="password123")
        self.assertEqual(self.client.get(reverse('accounts:serve_student_resume', kwargs={'username': 'res_student'})).status_code, 403)

    def test_resume_replacement_physical_cleanup(self):
        u = User.objects.create_user(username="repl_stu", password="password123", role=User.Role.STUDENT, first_name="Repl", last_name="User")
        pdf_1 = SimpleUploadedFile("resume_v1.pdf", VALID_PDF_BYTES, content_type="application/pdf")
        prof = StudentProfile.objects.create(user=u, institution=self.inst, resume_file=pdf_1)
        old_path = prof.resume_file.name
        self.assertTrue(prof.resume_file.storage.exists(old_path))

        # Upload replacement resume v2 via profile edit form
        self.client.login(username="repl_stu", password="password123")
        pdf_2 = SimpleUploadedFile("resume_v2.pdf", VALID_PDF_BYTES, content_type="application/pdf")
        post_data = {
            'first_name': 'Repl',
            'last_name': 'User',
            'email': 'repl@test.com',
            'degree': StudentProfile.Degree.BTECH,
            'branch': StudentProfile.Branch.CSE,
            'current_year': 3,
            'cgpa': '8.50',
            'graduation_year': 2026,
            'resume_file': pdf_2,
        }
        resp = self.client.post(reverse('accounts:profile_edit'), post_data)
        self.assertEqual(resp.status_code, 302)

        prof.refresh_from_db()
        new_path = prof.resume_file.name
        self.assertNotEqual(old_path, new_path)
        self.assertTrue(prof.resume_file.storage.exists(new_path))
        # Old file must be physically deleted from storage
        self.assertFalse(prof.resume_file.storage.exists(old_path))

    def test_delete_student_resume_physical_cleanup(self):
        u = User.objects.create_user(username="del_res_stu", password="password123", role=User.Role.STUDENT)
        pdf_file = SimpleUploadedFile("sample.pdf", VALID_PDF_BYTES, content_type="application/pdf")
        prof = StudentProfile.objects.create(user=u, institution=self.inst, resume_file=pdf_file)
        file_path = prof.resume_file.name
        self.assertTrue(prof.resume_file.storage.exists(file_path))

        self.client.login(username="del_res_stu", password="password123")
        resp = self.client.post(reverse('accounts:delete_student_resume'))
        self.assertEqual(resp.status_code, 302)
        
        prof.refresh_from_db()
        self.assertFalse(prof.has_resume)
        self.assertFalse(bool(prof.resume_file.name))
        # Verify physical deletion
        self.assertFalse(prof.resume_file.storage.exists(file_path))

    def test_public_portfolio_privacy_and_visibility_preferences(self):
        u = User.objects.create_user(
            username="priya_portfolio", password="password123", role=User.Role.STUDENT,
            first_name="Priya", last_name="Nair", email="private_priya@test.com", phone="+91 98765 00000"
        )
        prof = StudentProfile.objects.create(
            user=u, institution=self.inst, degree=StudentProfile.Degree.BTECH, branch=StudentProfile.Branch.CSE,
            cgpa=9.40, roll_number="ROLL-PRIYA-99", github_url="https://github.com/priyanair",
            is_portfolio_public=False, show_academic_scores=False, show_external_links=False
        )
        
        # 1. By default is_portfolio_public=False: Anonymous visitor receives 403 Forbidden
        resp_anon = self.client.get(reverse('accounts:public_portfolio', kwargs={'username': 'priya_portfolio'}))
        self.assertEqual(resp_anon.status_code, 403)
        self.assertContains(resp_anon, "Private Candidate Portfolio", status_code=403)

        # 2. Candidate themselves CAN view private preview when authenticated
        self.client.login(username="priya_portfolio", password="password123")
        resp_owner = self.client.get(reverse('accounts:public_portfolio', kwargs={'username': 'priya_portfolio'}))
        self.assertEqual(resp_owner.status_code, 200)
        self.assertContains(resp_owner, "Private Candidate Preview")
        self.client.logout()

        # 3. Enable public portfolio, but keep scores and links private
        prof.is_portfolio_public = True
        prof.show_academic_scores = False
        prof.show_external_links = False
        prof.save()

        resp_public = self.client.get(reverse('accounts:public_portfolio', kwargs={'username': 'priya_portfolio'}))
        self.assertEqual(resp_public.status_code, 200)
        self.assertContains(resp_public, "Priya Nair")
        # Academic scores hidden
        self.assertNotContains(resp_public, "9.40")
        self.assertNotContains(resp_public, "ROLL-PRIYA-99")
        # External links hidden
        self.assertNotContains(resp_public, "https://github.com/priyanair")
        # Sensitive contact details ALWAYS hidden
        self.assertNotContains(resp_public, "+91 98765 00000")
        self.assertNotContains(resp_public, "private_priya@test.com")
        self.assertNotContains(resp_public, "/accounts/resume/download/")

        # 4. Enable scores and links
        prof.show_academic_scores = True
        prof.show_external_links = True
        prof.save()

        resp_full = self.client.get(reverse('accounts:public_portfolio', kwargs={'username': 'priya_portfolio'}))
        self.assertEqual(resp_full.status_code, 200)
        self.assertContains(resp_full, "9.40")
        self.assertContains(resp_full, "https://github.com/priyanair")
        # Contact info must still remain strictly private
        self.assertNotContains(resp_full, "+91 98765 00000")
        self.assertNotContains(resp_full, "private_priya@test.com")


class RecruiterWorkspaceTests(TestCase):
    def setUp(self):
        from datetime import timedelta
        from django.utils import timezone
        from skills.models import Skill, StudentSkill

        self.inst = Institution.objects.create(name="IIT Delhi", code="IITD-01", city="New Delhi", state="Delhi")
        self.company_a = Company.objects.create(name="Alpha Corp", industry="IT Services", location="Bengaluru")
        self.company_b = Company.objects.create(name="Beta Ltd", industry="Finance", location="Mumbai")

        # Recruiter A
        self.recruiter_user_a = User.objects.create_user(
            username="recruiter_a", password="password123", email="rec_a@alpha.com",
            first_name="Aarav", last_name="Sharma", role=User.Role.RECRUITER
        )
        self.rec_profile_a = RecruiterProfile.objects.create(
            user=self.recruiter_user_a, company=self.company_a,
            designation="Talent Lead", department="Campus Recruiting"
        )

        # Recruiter B
        self.recruiter_user_b = User.objects.create_user(
            username="recruiter_b", password="password123", email="rec_b@beta.com",
            first_name="Bhavna", last_name="Patel", role=User.Role.RECRUITER
        )
        self.rec_profile_b = RecruiterProfile.objects.create(
            user=self.recruiter_user_b, company=self.company_b,
            designation="HR Manager", department="People Operations"
        )

        # Student 1 (Public portfolio)
        self.student_user_1 = User.objects.create_user(
            username="student_one", password="password123", email="student1@college.edu",
            first_name="Rohan", last_name="Verma", phone="9988776655", role=User.Role.STUDENT
        )
        self.student_1 = StudentProfile.objects.create(
            user=self.student_user_1, institution=self.inst, degree=StudentProfile.Degree.BTECH,
            branch=StudentProfile.Branch.CSE, cgpa=8.80, graduation_year=2026,
            is_portfolio_public=True, show_academic_scores=True
        )

        # Student 2 (Private portfolio)
        self.student_user_2 = User.objects.create_user(
            username="student_two", password="password123", email="student2@college.edu",
            first_name="Sneha", last_name="Rao", phone="9988776644", role=User.Role.STUDENT
        )
        self.student_2 = StudentProfile.objects.create(
            user=self.student_user_2, institution=self.inst, degree=StudentProfile.Degree.BTECH,
            branch=StudentProfile.Branch.CSE, cgpa=9.10, graduation_year=2026,
            is_portfolio_public=False
        )

        # Skills
        self.python_skill = Skill.objects.create(name="Python", slug="python", category="Programming")
        StudentSkill.objects.create(student=self.student_1, skill=self.python_skill, proficiency_level=3)
        StudentSkill.objects.create(student=self.student_2, skill=self.python_skill, proficiency_level=4)

        today = timezone.now().date()

        # Recruiter A Opportunities
        self.opp_active = Opportunity.objects.create(
            recruiter=self.rec_profile_a, company=self.company_a, title="Software Engineer Intern",
            location="Bengaluru", deadline=today + timedelta(days=30), is_active=True
        )
        self.opp_closed = Opportunity.objects.create(
            recruiter=self.rec_profile_a, company=self.company_a, title="Backend Developer",
            location="Bengaluru", deadline=today + timedelta(days=15), is_active=False
        )
        self.opp_expired = Opportunity.objects.create(
            recruiter=self.rec_profile_a, company=self.company_a, title="Summer Intern",
            location="Bengaluru", deadline=today - timedelta(days=5), is_active=True
        )

        # Recruiter B Opportunity
        self.opp_b = Opportunity.objects.create(
            recruiter=self.rec_profile_b, company=self.company_b, title="Financial Analyst",
            location="Mumbai", deadline=today + timedelta(days=20), is_active=True
        )

        # Applications for Recruiter A
        self.app1 = Application.objects.create(
            student=self.student_1, opportunity=self.opp_active, status=Application.Status.APPLIED,
            compatibility_score=85.0
        )
        self.app2 = Application.objects.create(
            student=self.student_2, opportunity=self.opp_active, status=Application.Status.UNDER_REVIEW,
            compatibility_score=90.0
        )

        # Application for Recruiter B
        self.app_b1 = Application.objects.create(
            student=self.student_1, opportunity=self.opp_b, status=Application.Status.SHORTLISTED,
            compatibility_score=70.0
        )

    def test_recruiter_dashboard_metrics_and_isolation(self):
        self.client.login(username="recruiter_a", password="password123")
        resp = self.client.get(reverse('accounts:recruiter_dashboard'))
        self.assertEqual(resp.status_code, 200)

        # Scoped metrics strictly to Recruiter A
        self.assertEqual(resp.context['total_postings'], 3)
        self.assertEqual(resp.context['active_postings'], 1)
        self.assertEqual(resp.context['closed_postings'], 1)
        self.assertEqual(resp.context['expired_postings'], 1)
        self.assertEqual(resp.context['total_applicants'], 2)
        self.assertEqual(resp.context['pending_review'], 2)
        self.assertEqual(resp.context['shortlisted_count'], 0)

        # Verified employer banner and company name
        self.assertContains(resp, "Alpha Corp")
        self.assertContains(resp, "Software Engineer Intern")
        # Recruiter B's opportunities must NOT appear
        self.assertNotContains(resp, "Financial Analyst")
        self.assertNotContains(resp, "Beta Ltd")

    def test_non_recruiter_access_restricted(self):
        # Student cannot access recruiter dashboard
        self.client.login(username="student_one", password="password123")
        resp = self.client.get(reverse('accounts:recruiter_dashboard'))
        self.assertEqual(resp.status_code, 302)

        # Student cannot access talent discovery
        resp_disc = self.client.get(reverse('accounts:candidate_discovery'))
        self.assertEqual(resp_disc.status_code, 302)

    def test_candidate_discovery_privacy_and_filters(self):
        self.client.login(username="recruiter_a", password="password123")
        resp = self.client.get(reverse('accounts:candidate_discovery'))
        self.assertEqual(resp.status_code, 200)

        # Student 1 has public portfolio -> visible
        self.assertContains(resp, "Rohan Verma")
        # Student 2 has private portfolio -> NOT visible in discovery
        self.assertNotContains(resp, "Sneha Rao")

        # Sensitive contact details NEVER rendered in candidate discovery
        self.assertNotContains(resp, "student1@college.edu")
        self.assertNotContains(resp, "9988776655")

        # Filter by skill
        resp_filter = self.client.get(reverse('accounts:candidate_discovery') + '?skill=Python')
        self.assertEqual(resp_filter.status_code, 200)
        self.assertContains(resp_filter, "Rohan Verma")

    def test_recruiter_company_profile_update(self):
        self.client.login(username="recruiter_a", password="password123")
        resp = self.client.post(reverse('accounts:profile_edit'), {
            'first_name': 'Aarav Updated',
            'last_name': 'Sharma Updated',
            'phone': '9123456789',
            'company_name': 'Alpha Global Technologies',
            'company_industry': 'Enterprise Cloud & AI',
            'company_website': 'https://alphaglobal.example.com',
            'company_location': 'Bengaluru, India',
            'company_description': 'Leading enterprise software innovator.',
            'company_logo_url': 'https://alphaglobal.example.com/logo.png',
            'designation': 'VP Campus Talent',
            'department': 'Global Talent Acquisition',
            'official_email': 'aarav.lead@alphaglobal.com',
            'linkedin_url': 'https://linkedin.com/in/aaravsharma',
        })
        self.assertEqual(resp.status_code, 302)

        self.company_a.refresh_from_db()
        self.rec_profile_a.refresh_from_db()
        self.recruiter_user_a.refresh_from_db()

        self.assertEqual(self.company_a.name, 'Alpha Global Technologies')
        self.assertEqual(self.company_a.industry, 'Enterprise Cloud & AI')
        self.assertEqual(self.rec_profile_a.designation, 'VP Campus Talent')
        self.assertEqual(self.recruiter_user_a.first_name, 'Aarav Updated')

        # Company B must remain unchanged
        self.company_b.refresh_from_db()
        self.assertEqual(self.company_b.name, 'Beta Ltd')

    def test_cgpa_privacy_and_discovery_filtering(self):
        """
        Verify that students who hide academic scores cannot have their CGPA
        inferred via min_cgpa filters, probing, or list ordering.
        """
        # Student with high CGPA (9.60) but show_academic_scores=False
        u_hidden = User.objects.create_user(
            username="ananya_hidden", password="password123", email="ananya@test.com",
            first_name="Ananya", last_name="Gupta", role=User.Role.STUDENT
        )
        StudentProfile.objects.create(
            user=u_hidden, institution=self.inst, degree=StudentProfile.Degree.BTECH,
            branch=StudentProfile.Branch.CSE, cgpa=9.60, is_portfolio_public=True,
            show_academic_scores=False
        )

        self.client.login(username="recruiter_a", password="password123")

        # 1. General discovery query: Ananya is visible, but her exact score is masked
        resp = self.client.get(reverse('accounts:candidate_discovery'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Ananya Gupta")
        self.assertContains(resp, "CGPA: Private")
        self.assertNotContains(resp, "9.60")

        # 2. Recruiter filters by min_cgpa=9.0:
        # Ananya's CGPA is 9.60, BUT because show_academic_scores=False,
        # she must be EXCLUDED from CGPA filtering to prevent probing/inference.
        resp_cgpa = self.client.get(reverse('accounts:candidate_discovery') + '?min_cgpa=9.0')
        self.assertEqual(resp_cgpa.status_code, 200)
        self.assertNotContains(resp_cgpa, "Ananya Gupta")

        # 3. Rohan Verma (cgpa=8.80, show_academic_scores=True) matches min_cgpa=8.5
        resp_rohan = self.client.get(reverse('accounts:candidate_discovery') + '?min_cgpa=8.5')
        self.assertEqual(resp_rohan.status_code, 200)
        self.assertContains(resp_rohan, "Rohan Verma")
        self.assertNotContains(resp_rohan, "Ananya Gupta")

    def test_multiple_recruiters_under_one_company(self):
        """
        Verify that multiple recruiters can belong to one company without
        overwriting each other's individual contact profiles.
        """
        # Recruiter C under Alpha Corp
        user_c = User.objects.create_user(
            username="recruiter_c", password="password123", email="rec_c@alpha.com",
            first_name="Chirag", last_name="Mehta", role=User.Role.RECRUITER
        )
        rec_profile_c = RecruiterProfile.objects.create(
            user=user_c, company=self.company_a,
            designation="Technical Sourcing Specialist", department="Engineering Hiring",
            official_email="chirag@alpha.com"
        )

        # Recruiter A updates their personal details and company description
        self.client.login(username="recruiter_a", password="password123")
        resp = self.client.post(reverse('accounts:profile_edit'), {
            'first_name': 'Aarav Senior',
            'last_name': 'Sharma',
            'phone': '9876500001',
            'company_name': 'Alpha Corp',
            'company_industry': 'IT Services',
            'company_location': 'Bengaluru',
            'company_description': 'Updated company description by Recruiter A.',
            'designation': 'Senior Director Campus',
            'department': 'Talent Acquisition',
            'official_email': 'aarav.senior@alpha.com',
        })
        self.assertEqual(resp.status_code, 302)

        # Verify Recruiter C was NOT overwritten
        rec_profile_c.refresh_from_db()
        user_c.refresh_from_db()
        self.assertEqual(user_c.first_name, 'Chirag')
        self.assertEqual(rec_profile_c.designation, 'Technical Sourcing Specialist')
        self.assertEqual(rec_profile_c.official_email, 'chirag@alpha.com')

        # Verify shared company description updated
        self.company_a.refresh_from_db()
        self.assertEqual(self.company_a.description, 'Updated company description by Recruiter A.')
        self.assertEqual(rec_profile_c.company.description, 'Updated company description by Recruiter A.')

    def test_recruiter_sidebar_route_accessibility(self):
        """Verify that every functional route in the recruiter sidebar is accessible."""
        self.client.login(username="recruiter_a", password="password123")
        routes = [
            reverse('accounts:recruiter_dashboard'),
            reverse('opportunities:post_opportunity'),
            reverse('applications:recruiter_pipeline'),
            reverse('applications:recruiter_pipeline') + '?status=SHORTLISTED',
            reverse('applications:recruiter_pipeline') + '?status=INTERVIEW',
            reverse('accounts:candidate_discovery'),
            reverse('skills:assessment_list'),
            reverse('accounts:profile_edit'),
        ]
        for route in routes:
            resp = self.client.get(route)
            self.assertEqual(resp.status_code, 200, f"Route {route} failed with status {resp.status_code}")

    def test_resume_authorization_lifecycle(self):
        """
        Verify that a recruiter can access resumes of applicants across active,
        shortlisted, interview, accepted, and rejected statuses, but cannot access
        resumes of candidates who never applied.
        """
        import os
        from django.core.files.uploadedfile import SimpleUploadedFile
        from accounts.models import private_resume_storage

        # Attach real resume to Student 1
        pdf_content = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"
        upload = SimpleUploadedFile("rohan_cv.pdf", pdf_content, content_type="application/pdf")
        self.student_1.resume_file.save("rohan_cv.pdf", upload)
        self.student_1.save()

        # Recruiter A has application from Student 1 -> 200 OK
        self.client.login(username="recruiter_a", password="password123")
        resp_applied = self.client.get(reverse('accounts:serve_student_resume', kwargs={'username': 'student_one'}))
        self.assertEqual(resp_applied.status_code, 200)

        # Status transition to SHORTLISTED -> still accessible
        self.app1.status = Application.Status.SHORTLISTED
        self.app1.save()
        resp_short = self.client.get(reverse('accounts:serve_student_resume', kwargs={'username': 'student_one'}))
        self.assertEqual(resp_short.status_code, 200)

        # Status transition to ACCEPTED -> still accessible for record retention
        self.app1.status = Application.Status.ACCEPTED
        self.app1.save()
        resp_acc = self.client.get(reverse('accounts:serve_student_resume', kwargs={'username': 'student_one'}))
        self.assertEqual(resp_acc.status_code, 200)

        # Status transition to REJECTED -> retained for compliance records
        self.app1.status = Application.Status.REJECTED
        self.app1.save()
        resp_rej = self.client.get(reverse('accounts:serve_student_resume', kwargs={'username': 'student_one'}))
        self.assertEqual(resp_rej.status_code, 200)

        # Recruiter B has NO application from Student 2: access must be 403 Forbidden
        self.client.login(username="recruiter_b", password="password123")
        # Student 2 never applied to Recruiter B
        resp_unauthorized = self.client.get(reverse('accounts:serve_student_resume', kwargs={'username': 'student_two'}))
        self.assertEqual(resp_unauthorized.status_code, 403)

        # Cleanup test file
        try:
            if self.student_1.resume_file and private_resume_storage.exists(self.student_1.resume_file.name):
                private_resume_storage.delete(self.student_1.resume_file.name)
        except Exception:
            pass


