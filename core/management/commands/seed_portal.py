from datetime import date, timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from accounts.models import (
    User, Institution, Company, StudentProfile, RecruiterProfile,
    FacultyProfile, InstitutionProfile, StudentProject
)
from skills.models import Skill, StudentSkill, Assessment, Question, AssessmentAttempt, LearningResource
from opportunities.models import Opportunity, OpportunitySkill, OpportunityBookmark
from applications.models import Application, InternshipProgressLog
from credentials.models import Credential
from collaborations.models import CollaborationOpportunity, FacultyCollaborationApplication
from skills.matching import SkillMatchingEngine

class Command(BaseCommand):
    help = "Seeds database with enterprise test records for Academia–Industry Connect (AIC) Platform"

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("Beginning seed process for Academia–Industry Connect (AIC) Platform..."))

        # 1. Institutions
        nitk, _ = Institution.objects.get_or_create(
            code="NITK-01",
            defaults={
                'name': "National Institute of Technology Karnataka (NITK Surathkal)",
                'city': "Mangaluru",
                'state': "Karnataka",
                'website': "https://www.nitk.ac.in",
                'contact_email': "placement@nitk.edu.in",
                'is_verified': True
            }
        )
        dtu, _ = Institution.objects.get_or_create(
            code="DTU-01",
            defaults={
                'name': "Delhi Technological University (DTU Delhi)",
                'city': "New Delhi",
                'state': "Delhi",
                'website': "https://dtu.ac.in",
                'contact_email': "tnp@dtu.ac.in",
                'is_verified': True
            }
        )
        iiit, _ = Institution.objects.get_or_create(
            code="IIIT-01",
            defaults={
                'name': "Indian Institute of Information Technology Allahabad (IIIT-A)",
                'city': "Prayagraj",
                'state': "Uttar Pradesh",
                'website': "https://www.iiita.ac.in",
                'contact_email': "placements@iiita.ac.in",
                'is_verified': True
            }
        )

        # 2. Companies
        tcs, _ = Company.objects.get_or_create(
            name="Tata Consultancy Services",
            defaults={
                'industry': "IT Services & Consulting",
                'website': "https://www.tcs.com",
                'location': "Bengaluru, Karnataka",
                'description': "Global leader in IT services, consulting, and business solutions driving digital transformation worldwide.",
                'is_verified': True
            }
        )
        zeta, _ = Company.objects.get_or_create(
            name="Zeta Cloud Technologies",
            defaults={
                'industry': "Cloud Infrastructure & FinTech",
                'website': "https://www.zeta.tech",
                'location': "Bengaluru, Karnataka",
                'description': "Next-generation cloud platforms and digital banking infrastructure with modern distributed microservices.",
                'is_verified': True
            }
        )
        infosys, _ = Company.objects.get_or_create(
            name="Infosys Digital Systems",
            defaults={
                'industry': "Enterprise Software & Cloud",
                'website': "https://www.infosys.com",
                'location': "Pune, Maharashtra",
                'description': "Pioneering digital services, AI technologies, and cloud-native solutions for global Fortune 500 enterprises.",
                'is_verified': True
            }
        )
        cognizant, _ = Company.objects.get_or_create(
            name="Cognizant Technology Solutions",
            defaults={
                'industry': "Digital Engineering & Analytics",
                'website': "https://www.cognizant.com",
                'location': "Hyderabad, Telangana",
                'description': "Engineering modern businesses through cloud software, automated pipelines, and intelligent data systems.",
                'is_verified': True
            }
        )

        # 3. Superuser
        admin_user, _ = User.objects.get_or_create(
            username="admin",
            defaults={
                'email': "admin@aic-portal.ac.in",
                'first_name': "Platform",
                'last_name': "Administrator",
                'is_staff': True,
                'is_superuser': True,
                'role': User.Role.INSTITUTION
            }
        )
        admin_user.set_password("admin123")
        admin_user.save()

        # 4. Standard Industry-Driven Skills Taxonomy
        skills_data = [
            ("Python Programming", "python-programming", Skill.Category.LANGUAGES, "High-level object-oriented language for backend systems, scripting, and data pipelines."),
            ("Django Web Framework", "django-web-framework", Skill.Category.FRAMEWORKS, "Batteries-included high-performance Python web framework emphasizing clean, pragmatic design."),
            ("Data Structures & Algorithms", "data-structures-algorithms", Skill.Category.LANGUAGES, "Core algorithmic problem solving, trees, graphs, dynamic programming, and complexity analysis."),
            ("Relational Databases & SQL", "relational-databases-sql", Skill.Category.DATABASES, "Relational schema design, SQL querying, indexing, query optimization, and transaction ACID properties."),
            ("Docker & Containerization", "docker-containerization", Skill.Category.CLOUD_DEVOPS, "Containerization, multi-stage builds, orchestration, image optimization, and reproducible environments."),
            ("React & Frontend Architecture", "react-frontend-architecture", Skill.Category.FRAMEWORKS, "Component-based declarative UI development, state management, and modern client applications."),
            ("RESTful API Engineering", "restful-api-engineering", Skill.Category.FRAMEWORKS, "HTTP semantics, status codes, authentication protocols, rate limiting, and API contract design."),
            ("Machine Learning & Scikit-Learn", "machine-learning-scikit-learn", Skill.Category.TOOLS, "Supervised & unsupervised algorithms, feature engineering, cross-validation, and metrics."),
            ("Technical Workplace Communication", "technical-workplace-communication", Skill.Category.PROFESSIONAL, "Cross-functional stakeholder collaboration, engineering documentation, and presentation."),
            ("Analytical Problem Solving", "analytical-problem-solving", Skill.Category.PROFESSIONAL, "Structured root cause analysis, debugging methodologies, and algorithmic decomposition."),
        ]

        skills_dict = {}
        for name, slug, cat, desc in skills_data:
            sk, _ = Skill.objects.get_or_create(
                slug=slug,
                defaults={
                    'name': name,
                    'category': cat,
                    'description': desc
                }
            )
            skills_dict[slug] = sk

        # 5. Assessments & Questions
        # Assessment A: Python & Backend Systems
        py_test, _ = Assessment.objects.get_or_create(
            title="Python & Backend Systems Assessment",
            defaults={
                'skill': skills_dict['python-programming'],
                'description': "Objective assessment testing Python internals, decorators, generators, memory management, and OOP.",
                'duration_minutes': 15,
                'pass_percentage': 60.0,
                'difficulty': Assessment.Difficulty.INTERMEDIATE
            }
        )
        if not py_test.questions.exists():
            Question.objects.create(
                assessment=py_test,
                question_text="In Python, what is the key difference between a generator function and a standard function returning a list?",
                option_a="Generators use more heap memory than lists",
                option_b="Generators yield values lazily one-by-one saving memory using iterators",
                option_c="Generators cannot be iterated over using a for-loop",
                option_d="Generators execute faster because they compile to machine code",
                correct_option="B",
                explanation="Generators use the yield statement to generate items on demand (lazy evaluation), allowing large or infinite sequences to be handled with O(1) memory footprint."
            )
            Question.objects.create(
                assessment=py_test,
                question_text="What is the purpose of the Global Interpreter Lock (GIL) in standard CPython?",
                option_a="To optimize multi-core execution of CPU-bound threads",
                option_b="To prevent memory leaks by enforcing garbage collection every 5 seconds",
                option_c="A mutex that protects access to Python objects, preventing multiple native threads from executing Python bytecodes at once",
                option_d="To encrypt variables stored in memory",
                correct_option="C",
                explanation="The GIL ensures thread-safety in CPython's reference-counting memory management by allowing only one native thread to hold the Python interpreter at any given moment."
            )
            Question.objects.create(
                assessment=py_test,
                question_text="Which Python decorator construct is best suited to convert a class method into a read-only attribute getter?",
                option_a="@staticmethod",
                option_b="@classmethod",
                option_c="@property",
                option_d="@abstractmethod",
                correct_option="C",
                explanation="@property allows a method to be accessed like an attribute while executing dynamic calculation under the hood."
            )
            Question.objects.create(
                assessment=py_test,
                question_text="What will be the output of `[i for i in range(5) if i % 2 == 0]`?",
                option_a="[1, 3, 5]",
                option_b="[0, 2, 4]",
                option_c="[2, 4]",
                option_d="[0, 1, 2, 3, 4]",
                correct_option="B",
                explanation="range(5) produces 0, 1, 2, 3, 4. Even numbers are 0, 2, 4."
            )

        # Assessment B: Data Structures & Algorithms
        dsa_test, _ = Assessment.objects.get_or_create(
            title="Data Structures & Algorithms Challenge",
            defaults={
                'skill': skills_dict['data-structures-algorithms'],
                'description': "Evaluates proficiency in Big-O time complexity, hashing, dynamic programming, and binary search.",
                'duration_minutes': 20,
                'pass_percentage': 60.0,
                'difficulty': Assessment.Difficulty.ADVANCED
            }
        )
        if not dsa_test.questions.exists():
            Question.objects.create(
                assessment=dsa_test,
                question_text="What is the average time complexity of searching for an element in a balanced Hash Table?",
                option_a="O(n log n)",
                option_b="O(log n)",
                option_c="O(1)",
                option_d="O(n)",
                correct_option="C",
                explanation="Hash tables offer average O(1) constant time lookup given a well-distributed hash function and low collision rate."
            )
            Question.objects.create(
                assessment=dsa_test,
                question_text="In a Binary Search Tree (BST), what traversal order outputs elements in strictly sorted ascending order?",
                option_a="Pre-order traversal",
                option_b="In-order traversal",
                option_c="Post-order traversal",
                option_d="Level-order traversal",
                correct_option="B",
                explanation="In-order traversal (Left -> Node -> Right) visits nodes in strictly increasing order in a valid BST."
            )
            Question.objects.create(
                assessment=dsa_test,
                question_text="Which algorithmic paradigm does the Merge Sort algorithm employ?",
                option_a="Greedy Choice",
                option_b="Divide and Conquer",
                option_c="Dynamic Programming",
                option_d="Backtracking",
                correct_option="B",
                explanation="Merge Sort divides the array into halves, sorts recursively, and merges the sorted subarrays in O(n log n) time."
            )

        # Assessment C: Django Web Framework
        dj_test, _ = Assessment.objects.get_or_create(
            title="Django Full-Stack Systems Assessment",
            defaults={
                'skill': skills_dict['django-web-framework'],
                'description': "Validates architectural understanding of Django ORM, query optimization, security, and middleware.",
                'duration_minutes': 15,
                'pass_percentage': 60.0,
                'difficulty': Assessment.Difficulty.INTERMEDIATE
            }
        )
        if not dj_test.questions.exists():
            Question.objects.create(
                assessment=dj_test,
                question_text="Which Django QuerySet method is used to eliminate the 'N+1 queries problem' for foreign-key one-to-many relationships?",
                option_a="prefetch_related()",
                option_b="select_related()",
                option_c="only()",
                option_d="defer()",
                correct_option="B",
                explanation="select_related() performs an SQL JOIN and includes the related fields in the SELECT statement, reducing database roundtrips to 1."
            )
            Question.objects.create(
                assessment=dj_test,
                question_text="What protection mechanism does the {% csrf_token %} tag provide in Django forms?",
                option_a="SQL Injection prevention",
                option_b="Cross-Site Scripting (XSS) escaping",
                option_c="Cross-Site Request Forgery (CSRF) protection",
                option_d="Brute force login mitigation",
                correct_option="C",
                explanation="CSRF tokens ensure that POST requests originate from authenticated user sessions on the genuine domain."
            )

        # 6. Learning Resources
        resources_data = [
            (skills_dict['python-programming'], "Python for Data Science & Systems", LearningResource.ResourceType.COURSE, "SWAYAM / NPTEL (IIT Madras)", "https://swayam.gov.in", 20, LearningResource.Difficulty.BEGINNER, "Official Government of India SWAYAM certified course covering foundational Python."),
            (skills_dict['python-programming'], "Scientific Computing with Python", LearningResource.ResourceType.COURSE, "freeCodeCamp", "https://www.freecodecamp.org", 30, LearningResource.Difficulty.INTERMEDIATE, "Comprehensive open-access certification in Python algorithms and data structures."),
            (skills_dict['django-web-framework'], "Django Official Tutorial & Documentation", LearningResource.ResourceType.DOCS, "Django Software Foundation", "https://docs.djangoproject.com", 15, LearningResource.Difficulty.BEGINNER, "The authoritative step-by-step documentation for building robust web applications."),
            (skills_dict['docker-containerization'], "Docker Hands-On Lab for Developers", LearningResource.ResourceType.PROJECT, "Docker Official", "https://docs.docker.com/get-started/", 10, LearningResource.Difficulty.INTERMEDIATE, "Practical container orchestration, image layers, and docker-compose deployment."),
            (skills_dict['data-structures-algorithms'], "CS50: Introduction to Computer Science", LearningResource.ResourceType.VIDEO, "Harvard University / edX", "https://cs50.harvard.edu", 40, LearningResource.Difficulty.INTERMEDIATE, "World-renowned foundational computer science curriculum covering algorithms, memory, and complexity."),
            (skills_dict['relational-databases-sql'], "PostgreSQL Architecture & Query Optimization", LearningResource.ResourceType.COURSE, "Coursera", "https://www.coursera.org", 15, LearningResource.Difficulty.INTERMEDIATE, "Deep dive into schema normalization, B-tree indexes, and ACID transaction isolation."),
        ]
        for sk, title, rtype, prov, url, hrs, diff, desc in resources_data:
            LearningResource.objects.get_or_create(
                skill=sk,
                title=title,
                defaults={
                    'resource_type': rtype,
                    'provider': prov,
                    'url': url,
                    'estimated_hours': hrs,
                    'difficulty': diff,
                    'description': desc
                }
            )

        # 7. Demo Accounts
        # Student 1: Aarav Sharma (High competency, verified credentials)
        u_aarav, _ = User.objects.get_or_create(
            username="student_aarav",
            defaults={
                'email': "aarav.sharma@nitk.edu.in",
                'first_name': "Aarav",
                'last_name': "Sharma",
                'role': User.Role.STUDENT,
                'is_verified': True
            }
        )
        u_aarav.set_password("password123")
        u_aarav.save()

        p_aarav, _ = StudentProfile.objects.get_or_create(
            user=u_aarav,
            defaults={
                'institution': nitk,
                'roll_number': "221CS042",
                'degree': StudentProfile.Degree.BTECH,
                'branch': StudentProfile.Branch.CSE,
                'current_year': 3,
                'cgpa': 8.85,
                'graduation_year': 2026,
                'bio': "3rd year Computer Science undergraduate passionate about distributed backend architecture, Python/Django microservices, and system reliability.",
                'github_url': "https://github.com/aarav-sharma-dev",
                'linkedin_url': "https://linkedin.com/in/aaravsharma-nitk",
                'portfolio_website': "https://aaravsharma.me",
                'resume_headline': "Aspiring Backend Systems Engineer | Python, Django, REST APIs, PostgreSQL",
                'resume_summary': "Authored open-source microservices, maintained 8.8+ CGPA, and completed institutional technical certifications. Eager for summer 2026 engineering internships."
            }
        )

        # Aarav's Skills
        ss_py, _ = StudentSkill.objects.get_or_create(
            student=p_aarav,
            skill=skills_dict['python-programming'],
            defaults={'proficiency_level': 3, 'is_assessed': True, 'assessment_score': 92.0, 'last_assessed_at': timezone.now(), 'verified_by_institution': True}
        )
        ss_dj, _ = StudentSkill.objects.get_or_create(
            student=p_aarav,
            skill=skills_dict['django-web-framework'],
            defaults={'proficiency_level': 3, 'is_assessed': True, 'assessment_score': 88.0, 'last_assessed_at': timezone.now(), 'verified_by_institution': True}
        )
        ss_sql, _ = StudentSkill.objects.get_or_create(
            student=p_aarav,
            skill=skills_dict['relational-databases-sql'],
            defaults={'proficiency_level': 2, 'is_assessed': False, 'assessment_score': 70.0}
        )
        ss_dsa, _ = StudentSkill.objects.get_or_create(
            student=p_aarav,
            skill=skills_dict['data-structures-algorithms'],
            defaults={'proficiency_level': 3, 'is_assessed': True, 'assessment_score': 85.0}
        )

        # Aarav's Projects
        StudentProject.objects.get_or_create(
            student=p_aarav,
            title="Distributed Task Queue & Scheduler",
            defaults={
                'description': "Built a reliable Redis-backed asynchronous task processor in Python with exponential backoff and dead-letter queues.",
                'tech_stack': "Python, Redis, Docker, SQLite",
                'github_url': "https://github.com/aarav-sharma-dev/task-queue",
                'live_demo_url': "https://queue.demo.net",
                'featured': True
            }
        )
        StudentProject.objects.get_or_create(
            student=p_aarav,
            title="Campus Placement Management Service",
            defaults={
                'description': "Django web platform facilitating placement recruitment drives, student resume parsing, and round-wise analytics.",
                'tech_stack': "Django, Bootstrap 5, Chart.js, PostgreSQL",
                'github_url': "https://github.com/aarav-sharma-dev/placement-portal",
                'featured': True
            }
        )

        # Student 2: Priya Patel (DTU)
        u_priya, _ = User.objects.get_or_create(
            username="student_priya",
            defaults={
                'email': "priya.patel@dtu.ac.in",
                'first_name': "Priya",
                'last_name': "Patel",
                'role': User.Role.STUDENT,
                'is_verified': True
            }
        )
        u_priya.set_password("password123")
        u_priya.save()

        p_priya, _ = StudentProfile.objects.get_or_create(
            user=u_priya,
            defaults={
                'institution': dtu,
                'roll_number': "22/IT/089",
                'degree': StudentProfile.Degree.BTECH,
                'branch': StudentProfile.Branch.IT,
                'current_year': 3,
                'cgpa': 7.90,
                'graduation_year': 2026,
                'bio': "Information Technology student specializing in frontend web engineering, React applications, and responsive UI design.",
                'resume_headline': "Frontend Software Engineer | React, UI/UX, REST APIs",
                'resume_summary': "Building accessible, performant client applications with modular UI components."
            }
        )
        StudentSkill.objects.get_or_create(
            student=p_priya,
            skill=skills_dict['react-frontend-architecture'],
            defaults={'proficiency_level': 3, 'is_assessed': True, 'assessment_score': 80.0}
        )
        StudentSkill.objects.get_or_create(
            student=p_priya,
            skill=skills_dict['restful-api-engineering'],
            defaults={'proficiency_level': 2, 'is_assessed': True, 'assessment_score': 72.0}
        )

        # Recruiter 1: Vikram Mehta (TCS)
        u_vikram, _ = User.objects.get_or_create(
            username="recruiter_vikram",
            defaults={
                'email': "vikram.mehta@tcs.com",
                'first_name': "Vikram",
                'last_name': "Mehta",
                'role': User.Role.RECRUITER,
                'is_verified': True
            }
        )
        u_vikram.set_password("password123")
        u_vikram.save()

        p_vikram, _ = RecruiterProfile.objects.get_or_create(
            user=u_vikram,
            defaults={
                'company': tcs,
                'designation': "Lead Technical Recruiter",
                'department': "University & Campus Relations",
                'official_email': "vikram.mehta@tcs.com",
                'linkedin_url': "https://linkedin.com/in/vikram-mehta-hr"
            }
        )

        # Recruiter 2: Ananya Rao (Zeta)
        u_ananya, _ = User.objects.get_or_create(
            username="recruiter_ananya",
            defaults={
                'email': "ananya.rao@zeta.tech",
                'first_name': "Ananya",
                'last_name': "Rao",
                'role': User.Role.RECRUITER,
                'is_verified': True
            }
        )
        u_ananya.set_password("password123")
        u_ananya.save()

        p_ananya, _ = RecruiterProfile.objects.get_or_create(
            user=u_ananya,
            defaults={
                'company': zeta,
                'designation': "Head of Engineering Campus Talent",
                'department': "Cloud Platforms Hiring",
                'official_email': "ananya.rao@zeta.tech"
            }
        )

        # Faculty 1: Dr. Rajesh Sharma (NITK)
        u_faculty, _ = User.objects.get_or_create(
            username="faculty_dr_sharma",
            defaults={
                'email': "rajesh.sharma@nitk.edu.in",
                'first_name': "Rajesh",
                'last_name': "Sharma",
                'role': User.Role.FACULTY,
                'is_verified': True
            }
        )
        u_faculty.set_password("password123")
        u_faculty.save()

        p_faculty, _ = FacultyProfile.objects.get_or_create(
            user=u_faculty,
            defaults={
                'institution': nitk,
                'department': "Computer Science & Engineering",
                'designation': "Professor & Dean (Industry Relations)",
                'specialization': "Cloud Distributed Systems & Network Architecture",
                'research_areas': "Edge Computing, Software-Defined Networks, Autonomous Resource Scheduling",
                'experience_years': 16
            }
        )

        # Institution Placement Officer (TPO NITK)
        u_tpo, _ = User.objects.get_or_create(
            username="tpo_officer",
            defaults={
                'email': "tpo.head@nitk.edu.in",
                'first_name': "Suresh",
                'last_name': "Bhat",
                'role': User.Role.INSTITUTION,
                'is_verified': True
            }
        )
        u_tpo.set_password("password123")
        u_tpo.save()

        InstitutionProfile.objects.get_or_create(
            user=u_tpo,
            defaults={
                'institution': nitk,
                'designation': "Chief Training & Placement Officer (TPO)",
                'office_contact': "+91-824-2474000"
            }
        )

        # 8. Opportunities
        # Opp 1: TCS Backend Python/Django Intern
        opp1, _ = Opportunity.objects.get_or_create(
            recruiter=p_vikram,
            title="Backend Python & Django Engineering Intern",
            defaults={
                'company': tcs,
                'opportunity_type': Opportunity.OpportunityType.INTERNSHIP,
                'work_mode': Opportunity.WorkMode.HYBRID,
                'location': "Bengaluru, Karnataka",
                'stipend_amount': 25000.00,
                'stipend_type': Opportunity.StipendType.MONTHLY,
                'duration_months': 6,
                'openings': 4,
                'min_cgpa': 7.0,
                'allowed_degrees': "B.Tech, B.E., M.Tech, MCA",
                'allowed_batches': "2025, 2026",
                'deadline': date.today() + timedelta(days=45),
                'description': "Join TCS Research & Innovation Labs to build resilient microservices, scalable REST APIs, and database pipelines using Python and Django. Interns collaborate directly with principal architects.",
                'responsibilities': "1. Develop and unit-test high-throughput Django REST endpoints.\n2. Optimize relational database queries and write migrations.\n3. Integrate automated test suites and assist with containerized deployments.",
                'eligibility_criteria': "Strong foundations in Python, understanding of web architectures, minimum 7.0 CGPA."
            }
        )
        OpportunitySkill.objects.get_or_create(opportunity=opp1, skill=skills_dict['python-programming'], defaults={'min_proficiency': 3, 'weight': 2.0, 'is_mandatory': True})
        OpportunitySkill.objects.get_or_create(opportunity=opp1, skill=skills_dict['django-web-framework'], defaults={'min_proficiency': 3, 'weight': 1.5, 'is_mandatory': True})
        OpportunitySkill.objects.get_or_create(opportunity=opp1, skill=skills_dict['relational-databases-sql'], defaults={'min_proficiency': 2, 'weight': 1.0, 'is_mandatory': False})
        OpportunitySkill.objects.get_or_create(opportunity=opp1, skill=skills_dict['docker-containerization'], defaults={'min_proficiency': 2, 'weight': 1.0, 'is_mandatory': False})

        # Opp 2: Zeta Cloud Apprentice
        opp2, _ = Opportunity.objects.get_or_create(
            recruiter=p_ananya,
            title="Cloud Infrastructure & DevOps Apprentice",
            defaults={
                'company': zeta,
                'opportunity_type': Opportunity.OpportunityType.APPRENTICESHIP,
                'work_mode': Opportunity.WorkMode.ONSITE,
                'location': "Bengaluru, Karnataka",
                'stipend_amount': 35000.00,
                'stipend_type': Opportunity.StipendType.MONTHLY,
                'duration_months': 12,
                'openings': 3,
                'min_cgpa': 7.5,
                'allowed_degrees': "B.Tech, B.E.",
                'allowed_batches': "2026",
                'deadline': date.today() + timedelta(days=30),
                'description': "National Apprenticeship Program in high-scale cloud platforms. Learn infrastructure-as-code, container lifecycle orchestration, and observability.",
                'responsibilities': "Build automated build pipelines, containerize microservices, monitor telemetry metrics.",
                'eligibility_criteria': "Prior familiarity with Linux environments and basic container tooling."
            }
        )
        OpportunitySkill.objects.get_or_create(opportunity=opp2, skill=skills_dict['docker-containerization'], defaults={'min_proficiency': 3, 'weight': 2.0, 'is_mandatory': True})
        OpportunitySkill.objects.get_or_create(opportunity=opp2, skill=skills_dict['python-programming'], defaults={'min_proficiency': 2, 'weight': 1.5, 'is_mandatory': False})
        OpportunitySkill.objects.get_or_create(opportunity=opp2, skill=skills_dict['restful-api-engineering'], defaults={'min_proficiency': 2, 'weight': 1.0, 'is_mandatory': False})

        # Opp 3: Infosys Graduate Trainee Engineer
        opp3, _ = Opportunity.objects.get_or_create(
            recruiter=p_vikram,
            title="Graduate Trainee Engineer - Software Systems",
            defaults={
                'company': infosys,
                'opportunity_type': Opportunity.OpportunityType.JOB,
                'work_mode': Opportunity.WorkMode.HYBRID,
                'location': "Pune, Maharashtra",
                'stipend_amount': 8.50,
                'stipend_type': Opportunity.StipendType.LPA,
                'duration_months': 12,
                'openings': 10,
                'min_cgpa': 6.5,
                'allowed_degrees': "B.Tech, B.E., MCA",
                'allowed_batches': "2025, 2026",
                'deadline': date.today() + timedelta(days=60),
                'description': "Full-time campus placement for graduating engineers. Undergo advanced industry training in cloud software and enterprise digital transformation.",
                'responsibilities': "End-to-end software development, test automation, and enterprise support.",
                'eligibility_criteria': "Minimum 65% aggregate or 6.5 CGPA with no active backlogs."
            }
        )
        OpportunitySkill.objects.get_or_create(opportunity=opp3, skill=skills_dict['data-structures-algorithms'], defaults={'min_proficiency': 3, 'weight': 2.0, 'is_mandatory': True})
        OpportunitySkill.objects.get_or_create(opportunity=opp3, skill=skills_dict['analytical-problem-solving'], defaults={'min_proficiency': 3, 'weight': 1.5, 'is_mandatory': True})
        OpportunitySkill.objects.get_or_create(opportunity=opp3, skill=skills_dict['python-programming'], defaults={'min_proficiency': 2, 'weight': 1.0, 'is_mandatory': False})

        # 9. Verified Credentials
        cred_aws, _ = Credential.objects.get_or_create(
            student=p_aarav,
            title="AWS Certified Solutions Architect - Associate",
            defaults={
                'institution': nitk,
                'issuing_organization': "Amazon Web Services (AWS)",
                'credential_id': "AWS-SAA-2025-9981A",
                'issue_date': date(2025, 11, 10),
                'certificate_url': "https://aws.amazon.com/verification/AWS-SAA-9981A",
                'status': Credential.Status.VERIFIED,
                'verified_by': u_tpo,
                'verified_at': timezone.now() - timedelta(days=10),
            }
        )
        cred_aws.skills.add(skills_dict['python-programming'], skills_dict['docker-containerization'])
        cred_aws.generate_signed_token()
        cred_aws.save()

        cred_nptel, _ = Credential.objects.get_or_create(
            student=p_aarav,
            title="NPTEL Elite Gold: Python for Data Science",
            defaults={
                'institution': nitk,
                'issuing_organization': "IIT Madras / NPTEL",
                'credential_id': "NPTEL25CS1049281",
                'issue_date': date(2025, 10, 15),
                'certificate_url': "https://nptel.ac.in/verify/NPTEL25CS1049281",
                'status': Credential.Status.VERIFIED,
                'verified_by': u_tpo,
                'verified_at': timezone.now() - timedelta(days=20),
            }
        )
        cred_nptel.skills.add(skills_dict['python-programming'])
        cred_nptel.generate_signed_token()
        cred_nptel.save()

        # 10. Student Applications & End-to-End Demo Workflow
        # Aarav applied to TCS Backend Intern
        match1 = SkillMatchingEngine.calculate_match(p_aarav, opp1)
        safe_cached_breakdown1 = {
            'match_percentage': match1['match_percentage'],
            'matched_count': match1['matched_count'],
            'total_required': match1['total_required'],
            'explanation': match1['explanation'],
            'cgpa_eligible': match1['cgpa_eligible'],
            'matched_skills': match1['matched_skills'],
            'missing_skills': match1['missing_skills'],
        }
        app1, _ = Application.objects.get_or_create(
            student=p_aarav,
            opportunity=opp1,
            defaults={
                'status': Application.Status.SHORTLISTED,
                'cover_letter': "I have built production Django applications and maintain verified credentials in Python systems. I am excited to contribute to TCS Innovation Labs.",
                'compatibility_score': match1['match_percentage'],
                'match_breakdown_cached': safe_cached_breakdown1,
                'recruiter_notes': "Strong proficiency demonstrated in Python and Django. Institutional credential verified. Shortlisted for Technical Round 1.",
                'interview_details': "Technical Interview scheduled for 28th Nov, 11:30 AM IST via MS Teams."
            }
        )

        # Weekly Progress Logs for Aarav's Internship
        log1, _ = InternshipProgressLog.objects.get_or_create(
            application=app1,
            week_number=1,
            defaults={
                'title': "Sprint 1: Repository Onboarding & Architecture Review",
                'work_completed': "Set up local development container environments, reviewed microservices architecture, and resolved 2 backlog issues.",
                'skills_applied': "Python, Git, Django, Docker",
                'challenges_and_solutions': "Overcame localized PostgreSQL port binding conflict by utilizing custom container network aliases.",
                'mentor_feedback': "Excellent onboarding velocity and structured code commits.",
                'mentor_rating': 5,
                'reviewed_by': u_faculty,
                'reviewed_at': timezone.now() - timedelta(days=5)
            }
        )

        # Priya applied to Infosys
        match2 = SkillMatchingEngine.calculate_match(p_priya, opp3)
        safe_cached_breakdown2 = {
            'match_percentage': match2['match_percentage'],
            'matched_count': match2['matched_count'],
            'total_required': match2['total_required'],
            'explanation': match2['explanation'],
            'cgpa_eligible': match2['cgpa_eligible'],
            'matched_skills': match2['matched_skills'],
            'missing_skills': match2['missing_skills'],
        }
        Application.objects.get_or_create(
            student=p_priya,
            opportunity=opp3,
            defaults={
                'status': Application.Status.UNDER_REVIEW,
                'cover_letter': "I am eager to begin my engineering career with Infosys Digital.",
                'compatibility_score': match2['match_percentage'],
                'match_breakdown_cached': safe_cached_breakdown2
            }
        )

        # 11. Faculty Industry Collaborations
        collab1, _ = CollaborationOpportunity.objects.get_or_create(
            posted_by=u_vikram,
            title="Joint Industry–Academia R&D: AI for Microgrid Energy Management",
            defaults={
                'company': tcs,
                'collaboration_type': CollaborationOpportunity.CollabType.RESEARCH,
                'target_departments': "Computer Science & Engineering, Electrical Engineering",
                'duration': "6 Months",
                'funding_or_grant': "₹4,50,000 Research Grant",
                'location': "Hybrid / NITK Campus Lab & Virtual",
                'deadline': date.today() + timedelta(days=60),
                'description': "Joint collaborative initiative between TCS Innovation Labs and premier academic institutions to investigate distributed edge AI models for intelligent microgrid energy distribution.",
                'expected_outcomes': "2 Scopus-indexed research publications, 1 joint patent filing, open-source dataset.",
                'eligibility': "Tenured faculty with active lab infrastructure and PhD guidance experience."
            }
        )

        collab2, _ = CollaborationOpportunity.objects.get_or_create(
            posted_by=u_ananya,
            title="Faculty Industry Immersion Program 2026: Cloud Distributed Systems",
            defaults={
                'company': zeta,
                'collaboration_type': CollaborationOpportunity.CollabType.FACULTY_INTERNSHIP,
                'target_departments': "Computer Science, Information Technology",
                'duration': "4 Weeks (Summer 2026)",
                'funding_or_grant': "Fully Sponsored + ₹50,000 Honorarium",
                'location': "Zeta Tech Park, Bengaluru",
                'deadline': date.today() + timedelta(days=75),
                'description': "Intensive industry sabbatical for university faculty members to work alongside cloud platform architects on production financial cloud infrastructure.",
                'expected_outcomes': "Curriculum modernization and joint student capstone mentorship.",
                'eligibility': "Associate or Full Professors teaching Operating Systems, Cloud, or Distributed Systems."
            }
        )

        collab3, _ = CollaborationOpportunity.objects.get_or_create(
            posted_by=u_ananya,
            title="Specialized Technical Workshop: Enterprise DevOps & CI/CD Pipelines",
            defaults={
                'company': zeta,
                'collaboration_type': CollaborationOpportunity.CollabType.WORKSHOP,
                'target_departments': "Computer Science, IT, Electronics",
                'duration': "3 Days (Hands-on)",
                'funding_or_grant': "Fully Sponsored + Tool Licenses",
                'location': "Hybrid / Campus Labs",
                'deadline': date.today() + timedelta(days=45),
                'description': "Three-day hands-on technology immersion conducted by industry DevOps architects covering Docker, Kubernetes clusters, and automated release gates.",
                'expected_outcomes': "Hands-on lab certificates, curriculum updates, and student capstone mentors.",
                'eligibility': "Faculty coordinators and final-year engineering students."
            }
        )

        collab4, _ = CollaborationOpportunity.objects.get_or_create(
            posted_by=u_vikram,
            title="Industry Capstone Mentorship: High-Scale Distributed Financial Systems",
            defaults={
                'company': tcs,
                'collaboration_type': CollaborationOpportunity.CollabType.CONSULTANCY,
                'target_departments': "Computer Science, Information Technology, AI",
                'duration': "4 Months (Academic Semester)",
                'funding_or_grant': "₹1,50,000 Project Stipend",
                'location': "Virtual / Weekly Mentorship",
                'deadline': date.today() + timedelta(days=90),
                'description': "Direct industry co-mentorship for undergraduate capstone teams building fault-tolerant microservices, distributed transaction ledgers, and API telemetry.",
                'expected_outcomes': "Working open-source prototype, student pre-placement interviews, joint patent exploration.",
                'eligibility': "Faculty guides and nominated student capstone groups."
            }
        )

        # Faculty proposal submission
        FacultyCollaborationApplication.objects.get_or_create(
            faculty=p_faculty,
            opportunity=collab1,
            defaults={
                'proposal': "The High Performance Computing Lab at NITK has 3 dedicated servers and 4 PhD scholars ready to benchmark distributed edge heuristics against grid telemetry datasets.",
                'experience_summary': "Authored 18 peer-reviewed papers in IEEE Transactions on Cloud and Systems.",
                'status': FacultyCollaborationApplication.Status.APPROVED
            }
        )

        self.stdout.write(self.style.SUCCESS("Database seeded successfully with rich realistic demo data!"))
        self.stdout.write(self.style.SUCCESS("Demo credentials summary:"))
        self.stdout.write("  Student:    student_aarav   / password123")
        self.stdout.write("  Student 2:  student_priya   / password123")
        self.stdout.write("  Recruiter:  recruiter_vikram / password123")
        self.stdout.write("  Faculty:    faculty_dr_sharma / password123")
        self.stdout.write("  TPO / Inst: tpo_officer     / password123")
        self.stdout.write("  Superuser:  admin           / admin123")
