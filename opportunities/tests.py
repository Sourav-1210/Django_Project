from datetime import timedelta
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from accounts.models import User, Company, RecruiterProfile
from opportunities.models import Opportunity

class OpportunityRecruiterTests(TestCase):
    def setUp(self):
        self.today = timezone.now().date()
        self.comp_a = Company.objects.create(name="TechCorp", industry="IT", location="Hyderabad")
        self.comp_b = Company.objects.create(name="FinanceHub", industry="Finance", location="Mumbai")

        self.user_a = User.objects.create_user(username="rec_a", password="password123", role=User.Role.RECRUITER)
        self.recruiter_a = RecruiterProfile.objects.create(user=self.user_a, company=self.comp_a)

        self.user_b = User.objects.create_user(username="rec_b", password="password123", role=User.Role.RECRUITER)
        self.recruiter_b = RecruiterProfile.objects.create(user=self.user_b, company=self.comp_b)

        self.opp_a = Opportunity.objects.create(
            recruiter=self.recruiter_a, company=self.comp_a,
            title="Backend Engineer Intern", location="Hyderabad",
            deadline=self.today + timedelta(days=20), is_active=True
        )

        self.opp_b = Opportunity.objects.create(
            recruiter=self.recruiter_b, company=self.comp_b,
            title="Risk Analyst", location="Mumbai",
            deadline=self.today + timedelta(days=20), is_active=True
        )

    def test_recruiter_can_toggle_own_opportunity_status(self):
        self.client.login(username="rec_a", password="password123")
        
        # Toggle from Active -> Closed
        resp = self.client.post(reverse('opportunities:toggle_opportunity_status', kwargs={'pk': self.opp_a.pk}))
        self.assertEqual(resp.status_code, 302)
        self.opp_a.refresh_from_db()
        self.assertFalse(self.opp_a.is_active)
        self.assertEqual(self.opp_a.status_label, 'Closed')

        # Toggle from Closed -> Reopened
        resp2 = self.client.post(reverse('opportunities:toggle_opportunity_status', kwargs={'pk': self.opp_a.pk}))
        self.assertEqual(resp2.status_code, 302)
        self.opp_a.refresh_from_db()
        self.assertTrue(self.opp_a.is_active)
        self.assertEqual(self.opp_a.status_label, 'Active')

    def test_recruiter_cannot_toggle_other_recruiter_opportunity(self):
        self.client.login(username="rec_a", password="password123")
        # Attempting to toggle Recruiter B's opportunity -> 404
        resp = self.client.post(reverse('opportunities:toggle_opportunity_status', kwargs={'pk': self.opp_b.pk}))
        self.assertEqual(resp.status_code, 404)
        self.opp_b.refresh_from_db()
        self.assertTrue(self.opp_b.is_active)

    def test_recruiter_cannot_edit_other_recruiter_opportunity(self):
        self.client.login(username="rec_a", password="password123")
        resp = self.client.get(reverse('opportunities:edit_opportunity', kwargs={'pk': self.opp_b.pk}))
        self.assertEqual(resp.status_code, 404)

    def test_recruiter_cannot_delete_other_recruiter_opportunity(self):
        self.client.login(username="rec_a", password="password123")
        resp = self.client.post(reverse('opportunities:delete_opportunity', kwargs={'pk': self.opp_b.pk}))
        self.assertEqual(resp.status_code, 404)
        self.assertTrue(Opportunity.objects.filter(pk=self.opp_b.pk).exists())

    def test_reopen_expired_posting_requires_future_deadline(self):
        # Create expired posting
        expired_opp = Opportunity.objects.create(
            recruiter=self.recruiter_a, company=self.comp_a,
            title="Expired Trainee", location="Hyderabad",
            deadline=self.today - timedelta(days=3), is_active=False
        )
        self.client.login(username="rec_a", password="password123")

        # Attempting to reopen without extending deadline must fail
        resp = self.client.post(reverse('opportunities:toggle_opportunity_status', kwargs={'pk': expired_opp.pk}))
        self.assertEqual(resp.status_code, 302)
        expired_opp.refresh_from_db()
        self.assertFalse(expired_opp.is_active)
        self.assertEqual(expired_opp.status_label, 'Expired')

    def test_opportunity_lifecycle_mutually_exclusive_counts(self):
        # Create additional opportunities for Recruiter A:
        # 1. Active: is_active=True, deadline in future
        # 2. Closed: is_active=False, deadline in future
        # 3. Expired: is_active=True, deadline in past
        # 4. Expired: is_active=False, deadline in past
        Opportunity.objects.create(
            recruiter=self.recruiter_a, company=self.comp_a, title="Active 2",
            location="Hyderabad", deadline=self.today + timedelta(days=10), is_active=True
        )
        Opportunity.objects.create(
            recruiter=self.recruiter_a, company=self.comp_a, title="Closed 1",
            location="Hyderabad", deadline=self.today + timedelta(days=10), is_active=False
        )
        Opportunity.objects.create(
            recruiter=self.recruiter_a, company=self.comp_a, title="Expired 1",
            location="Hyderabad", deadline=self.today - timedelta(days=5), is_active=True
        )
        Opportunity.objects.create(
            recruiter=self.recruiter_a, company=self.comp_a, title="Expired 2",
            location="Hyderabad", deadline=self.today - timedelta(days=10), is_active=False
        )

        self.client.login(username="rec_a", password="password123")
        resp = self.client.get(reverse('accounts:recruiter_dashboard'))
        self.assertEqual(resp.status_code, 200)

        # self.opp_a is active (1) + Active 2 (1) = 2 active
        # Closed 1 (1) = 1 closed
        # Expired 1 (1) + Expired 2 (1) = 2 expired
        # Total = 5
        self.assertEqual(resp.context['active_postings'], 2)
        self.assertEqual(resp.context['closed_postings'], 1)
        self.assertEqual(resp.context['expired_postings'], 2)
        self.assertEqual(resp.context['total_postings'], 5)

        # Mutually exclusive & exhaustive check: sum equals total postings
        sum_lifecycle = (
            resp.context['active_postings'] +
            resp.context['closed_postings'] +
            resp.context['expired_postings']
        )
        self.assertEqual(sum_lifecycle, resp.context['total_postings'])

