from typing import Dict, List, Any, Optional
from django.db.models import QuerySet
from accounts.models import StudentProfile
from skills.models import Skill, StudentSkill, LearningResource
from opportunities.models import Opportunity, OpportunitySkill
from credentials.models import Credential

class SkillMatchingEngine:
    """
    Deterministic Competency-Weighted Recommendation Engine.
    
    This engine evaluates candidate-opportunity fit using rule-based competency alignment,
    taking into account assessed proficiency levels (1-4), recruiter importance weights (0.5-2.0),
    mandatory requirements, institutional credential verification, and academic eligibility (CGPA).
    
    NOTE: In adherence to Academia–Industry Connect (AIC) competency specifications, this algorithm is strictly rule-based
    and deterministic; it does not utilize probabilistic AI or ML black-boxes.
    """

    @classmethod
    def calculate_match(cls, student: StudentProfile, opportunity: Opportunity) -> Dict[str, Any]:
        """
        Calculates the transparent compatibility score between a student and an opportunity.
        Returns a structured dictionary with percentage, matched skills, missing skills,
        and human-readable explanation.
        """
        req_skills_qs = opportunity.required_skills.select_related('skill').all()
        
        # If no specific skills required by opportunity, default baseline 100%
        if not req_skills_qs.exists():
            return {
                'match_percentage': 100,
                'matched_skills': [],
                'missing_skills': [],
                'total_required': 0,
                'matched_count': 0,
                'cgpa_eligible': student.cgpa >= opportunity.min_cgpa,
                'explanation': "This opportunity has no strict skill prerequisites specified. Baseline 100% alignment.",
                'learning_resources': [],
            }

        # Student's skills map: skill_id -> StudentSkill
        student_skills_map = {
            ss.skill_id: ss 
            for ss in student.skills.select_related('skill').all()
        }

        # Student's verified credentials skills set
        verified_skill_ids = set(
            Credential.objects.filter(
                student=student, 
                status=Credential.Status.VERIFIED
            ).values_list('skills__id', flat=True)
        )

        total_weight = 0.0
        weighted_score_accum = 0.0
        
        matched_skills: List[Dict[str, Any]] = []
        missing_skills: List[Dict[str, Any]] = []
        missing_skill_objects = []

        proficiency_labels = {1: 'Beginner', 2: 'Intermediate', 3: 'Advanced', 4: 'Expert'}

        for req in req_skills_qs:
            skill = req.skill
            weight = float(req.weight)
            min_prof = req.min_proficiency
            total_weight += weight

            student_skill: Optional[StudentSkill] = student_skills_map.get(skill.id)

            if student_skill:
                # Student possesses this skill
                stu_prof = student_skill.proficiency_level
                satisfaction = min(1.0, stu_prof / min_prof)

                # Credential bonus (+10% satisfaction if institution has verified a credential covering this skill)
                has_verified_cred = skill.id in verified_skill_ids
                if has_verified_cred:
                    satisfaction = min(1.0, satisfaction + 0.10)

                # Assessment confidence bonus (+5% if tested via MCQ assessment)
                if student_skill.is_assessed and student_skill.assessment_score >= 60.0:
                    satisfaction = min(1.0, satisfaction + 0.05)

                contribution = weight * satisfaction
                weighted_score_accum += contribution

                matched_skills.append({
                    'skill_id': skill.id,
                    'name': skill.name,
                    'category': skill.category,
                    'required_level': min_prof,
                    'required_label': proficiency_labels.get(min_prof, 'Intermediate'),
                    'student_level': stu_prof,
                    'student_label': proficiency_labels.get(stu_prof, 'Beginner'),
                    'satisfaction_pct': round(satisfaction * 100, 1),
                    'weight': weight,
                    'is_assessed': student_skill.is_assessed,
                    'has_verified_cred': has_verified_cred,
                })
            else:
                # Missing skill
                missing_skills.append({
                    'skill_id': skill.id,
                    'name': skill.name,
                    'category': skill.category,
                    'required_level': min_prof,
                    'required_label': proficiency_labels.get(min_prof, 'Intermediate'),
                    'weight': weight,
                    'is_mandatory': req.is_mandatory,
                })
                missing_skill_objects.append(skill)

        # Calculate final percentage
        raw_percentage = (weighted_score_accum / total_weight) * 100.0 if total_weight > 0 else 0.0
        final_percentage = max(0, min(100, round(raw_percentage)))

        # CGPA Check
        cgpa_eligible = student.cgpa >= opportunity.min_cgpa

        # Construct Transparent Explanation
        explanation_parts = [
            f"Competency Alignment Score: {final_percentage}%.",
            f"Matched {len(matched_skills)} of {req_skills_qs.count()} required competencies across {total_weight:.1f} total weighted points."
        ]

        if matched_skills:
            strong_matches = [m['name'] for m in matched_skills if m['satisfaction_pct'] >= 100]
            if strong_matches:
                explanation_parts.append(f"Full proficiency demonstrated in: {', '.join(strong_matches)}.")

        verified_boosts = [m['name'] for m in matched_skills if m.get('has_verified_cred')]
        if verified_boosts:
            explanation_parts.append(f"Institutional credential bonus applied for: {', '.join(verified_boosts)} (+10%).")

        if missing_skills:
            critical_missing = [m['name'] for m in missing_skills if m['weight'] >= 1.5]
            if critical_missing:
                explanation_parts.append(f"High-priority missing skills: {', '.join(critical_missing)}.")
            else:
                non_critical = [m['name'] for m in missing_skills]
                explanation_parts.append(f"Recommended areas to build: {', '.join(non_critical)}.")

        if not cgpa_eligible:
            explanation_parts.append(f"Note: Current CGPA ({student.cgpa}) is below recruiter's cutoff ({opportunity.min_cgpa}).")
        else:
            explanation_parts.append(f"Academic criterion met (CGPA {student.cgpa} >= {opportunity.min_cgpa}).")

        # Suggested Learning Resources for missing skills
        learning_resources = list(
            LearningResource.objects.filter(skill__in=missing_skill_objects)
            .select_related('skill')
            .order_by('difficulty')[:6]
        )

        return {
            'match_percentage': final_percentage,
            'matched_skills': matched_skills,
            'missing_skills': missing_skills,
            'total_required': req_skills_qs.count(),
            'matched_count': len(matched_skills),
            'cgpa_eligible': cgpa_eligible,
            'explanation': " ".join(explanation_parts),
            'learning_resources': learning_resources,
        }

    @classmethod
    def get_ranked_opportunities_for_student(
        cls, 
        student: StudentProfile, 
        queryset: Optional[QuerySet] = None
    ) -> List[Dict[str, Any]]:
        """
        Ranks all active opportunities for a student by deterministic compatibility score.
        """
        if queryset is None:
            queryset = Opportunity.objects.filter(is_active=True).select_related('company', 'recruiter')

        ranked_results = []
        for opp in queryset:
            match_data = cls.calculate_match(student, opp)
            ranked_results.append({
                'opportunity': opp,
                'match_percentage': match_data['match_percentage'],
                'matched_count': match_data['matched_count'],
                'total_required': match_data['total_required'],
                'cgpa_eligible': match_data['cgpa_eligible'],
                'explanation': match_data['explanation'],
                'matched_skills': match_data['matched_skills'],
                'missing_skills': match_data['missing_skills'],
            })

        # Sort descending by match percentage, then by CGPA eligibility, then by latest created
        ranked_results.sort(
            key=lambda x: (x['match_percentage'], x['cgpa_eligible'], x['opportunity'].created_at),
            reverse=True
        )
        return ranked_results

    @classmethod
    def get_ranked_candidates_for_opportunity(cls, opportunity: Opportunity) -> List[Dict[str, Any]]:
        """
        Ranks all applicants for an opportunity based on deterministic compatibility score.
        """
        applications = opportunity.applications.select_related(
            'student__user', 'student__institution'
        ).all()

        ranked_candidates = []
        for app in applications:
            student = app.student
            match_data = cls.calculate_match(student, opportunity)
            
            # Update application's cached score if changed
            if app.compatibility_score != match_data['match_percentage']:
                app.compatibility_score = match_data['match_percentage']
                app.match_breakdown_cached = {
                    'matched_count': match_data['matched_count'],
                    'total_required': match_data['total_required'],
                    'explanation': match_data['explanation'],
                    'cgpa_eligible': match_data['cgpa_eligible']
                }
                app.save(update_fields=['compatibility_score', 'match_breakdown_cached'])

            ranked_candidates.append({
                'application': app,
                'student': student,
                'match_percentage': match_data['match_percentage'],
                'matched_skills': match_data['matched_skills'],
                'missing_skills': match_data['missing_skills'],
                'explanation': match_data['explanation'],
                'cgpa_eligible': match_data['cgpa_eligible'],
            })

        ranked_candidates.sort(
            key=lambda x: (x['match_percentage'], x['cgpa_eligible'], x['application'].applied_at),
            reverse=True
        )
        return ranked_candidates
