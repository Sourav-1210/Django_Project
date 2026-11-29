# Academia–Industry Connect (AIC)

> **Enterprise Platform for Skill Mapping, Internships, Verified Credentials, and Placement Analytics**  
> A centralized, production-grade Django ecosystem connecting **Students**, **Industry Recruiters**, **Academic Faculty**, and **Institutions (Placement Cells)**.
> 
> **Tagline:** *Skill Mapping • Internships • Placement*

---

## Key Highlights

- **Backend:** Python + Django 6.1 (Clean MVC / MVT architecture, Django ORM with SQLite, Form validation, CSRF protection, Django Signing).
- **Frontend:** Responsive SaaS interface styled with Bootstrap 5, Bootstrap Icons, and vanilla JavaScript (no heavy node build steps or React frameworks required).
- **Color Theme:** Professional navy/slate (`#0f172a`), clean action blue (`#2563eb`), white, and restrained teal (`#0d9488`).
- **Data Visualizations:** Interactive Chart.js analytics for department-wise placements, skill-gap radar, and application funnel metrics.
- **Matching Engine:** Deterministic rule-based competency alignment algorithm (transparent, explainable, and zero black-box AI/ML claims).
- **Digital Credential Verification:** Cryptographic tamper-proof digital seals via `django.core.signing` with public verification endpoints.

---

## 4 Dedicated Role Portals

| Role | Capabilities | Test Username / Password |
|---|---|---|
| **Student / Learner** | Skill mapping, technical MCQ assessments, skill-gap reports, ranked opportunities, application tracking, weekly internship progress logbooks, public digital portfolio. | `student_aarav` / `password123`<br>`student_priya` / `password123` |
| **Industry Recruiter** | Opportunity posting with weighted skills, review candidates ranked by compatibility score, transparent match breakdown modal, application status management, publish FDPs. | `recruiter_vikram` / `password123`<br>`recruiter_ananya` / `password123` |
| **Academic Faculty** | Access to Faculty Development Programs (FDPs), industry immersion sabbaticals, joint R&D grants, corporate consultancy, review student internship logs & provide mentor ratings. | `faculty_dr_sharma` / `password123` |
| **Institution / TPO** | Placement analytics dashboard, department-wise stats, skill demand vs student proficiency radar, verify student credentials with cryptographic signatures, CSV export. | `tpo_officer` / `password123` |
| **Platform Administrator** | Full Django Admin management across all models, audits, and configurations. | `admin` / `admin123` |

---

## Deterministic Competency Matching Engine

In adherence to AIC competency specifications, candidate-opportunity matchmaking uses a **deterministic, rule-based mathematical formula**:

1. **Competency Satisfaction Ratio:**  
   For each required skill $s_i$ with recruiter importance weight $w_i \in [0.5, 2.0]$:
   $$r_i = \min\left(1.0, \frac{\text{student\_proficiency}}{\text{required\_proficiency}}\right)$$
2. **Institutional Credential Bonus:**  
   If the student holds an institution-verified certification covering skill $s_i$, a $+10\%$ boost is applied to that competency score:
   $$r_i = \min(1.0, r_i + 0.10)$$
3. **Assessment Confidence Bonus:**  
   If the student validated the skill via an objective timed MCQ assessment ($\ge 60\%$), a $+5\%$ confidence boost is applied.
4. **Weighted Aggregate Compatibility Percentage:**  
   $$\text{Compatibility Score} = \frac{\sum_{i=1}^n (w_i \times r_i)}{\sum_{i=1}^n w_i} \times 100$$
5. **Academic Eligibility Filter:**  
   Checks whether $\text{Student CGPA} \ge \text{Opportunity Minimum Cutoff}$ and flags eligibility notes transparently.
6. **Transparent Explainer Generation:**  
   Every match score produces a human-readable justification breaking down matched skills, missing skills, and institutional boosts.

---

## Industry-Driven Skill Taxonomy

The platform organizes technical competencies into clear engineering and professional domains:
- **Programming Languages:** Python, JavaScript, TypeScript, Java, C++, Go, Rust
- **Frameworks & Libraries:** Django, React, Node.js, Spring Boot, FastAPI
- **Databases & Storage:** PostgreSQL, MySQL, Redis, MongoDB
- **Cloud & DevOps:** Docker, Kubernetes, AWS, CI/CD, Linux Systems
- **Software Testing & QA:** Automated unit testing, integration tests, PyTest
- **Developer Tools & Systems:** Git, GitHub, REST APIs, GraphQL
- **Professional Skills:** Technical communication, agile project workflows

---

## Quick Setup & Run Instructions (Windows / PowerShell)

### 1. Prerequisites
- Python 3.10+ installed and added to `PATH`.

### 2. Setup Virtual Environment (Optional but Recommended)
```powershell
python -m venv venv
.\venv\Scripts\activate
```

### 3. Install Dependencies
```powershell
pip install -r requirements.txt
```

### 4. Apply Database Migrations
```powershell
python manage.py migrate
```

### 5. Seed Database Test Records
```powershell
python manage.py seed_portal
```

### 6. Run the Test Suite
```powershell
python manage.py test
```

### 7. Launch the Development Server
```powershell
python manage.py runserver
```

Open your browser at: **`http://127.0.0.1:8000/`**

---

## End-to-End Evaluation Workflow

You can test the complete academia-industry loop in 3 minutes:
1. **Student Assessment & Skill-Gap:**
   - Log in as `student_aarav` / `password123`.
   - Take the **Python & Backend Systems Assessment** under *Skill Assessments*.
   - Review your instant score, question explanations, and updated proficiency level.
   - Navigate to *Skill Gap Analysis* to compare your competencies against active job benchmarks.
2. **Ranked Opportunities & Application:**
   - Go to *Opportunities* &rarr; notice opportunities are sorted by match score (e.g. 88% Match).
   - Apply for an opening with a personalized statement.
3. **Recruiter Review & Shortlisting:**
   - Log out and sign in as `recruiter_vikram` / `password123`.
   - On the recruiter dashboard, click **Applicants (Ranked)** next to *Backend Python & Django Engineering Intern*.
   - View candidates ranked by compatibility score; click **Explain Match Score** to inspect the mathematical breakdown.
   - Update candidate status to *Shortlisted* or schedule an interview.
4. **Institutional Verification & Placement Analytics:**
   - Log out and sign in as `tpo_officer` / `password123`.
   - View live Chart.js visualizations for department-wise placements, skill demand gap, and application conversion funnel.
   - Open *Verification Queue* to approve student credentials with cryptographic digital seals.
   - Click *Export Placement CSV* to download student recruitment reports.

---

## Project Structure

```
DjangoPrjoject/
├── accounts/               # Custom User, Roles, Student/Recruiter/Faculty/Institution Profiles
│   ├── models.py
│   ├── forms.py
│   ├── views.py
│   ├── urls.py
│   └── tests.py
├── skills/                 # Shared Skill Taxonomy, Assessments, MCQs, Scoring, Matching Engine
│   ├── models.py
│   ├── matching.py         # Deterministic Rule-Based Recommendation Engine
│   ├── views.py
│   ├── urls.py
│   └── tests.py
├── opportunities/          # Job & Internship Postings with Weighted Skill Requirements
│   ├── models.py
│   ├── forms.py
│   ├── views.py
│   └── urls.py
├── applications/           # Candidate Applications, Ranking, Weekly Internship Progress Logs
│   ├── models.py
│   ├── forms.py
│   ├── views.py
│   └── urls.py
├── credentials/            # Certificate Submissions, Cryptographic Signing & Public Verification
│   ├── models.py
│   ├── forms.py
│   ├── views.py
│   └── urls.py
├── collaborations/         # Faculty Development Programs (FDPs), Joint R&D, Corporate Consultancy
│   ├── models.py
│   ├── forms.py
│   ├── views.py
│   └── urls.py
├── analytics/              # Placement Cell Dashboard, Chart.js Visualizations, CSV Exporter
│   ├── views.py
│   └── urls.py
├── core/                   # Landing Page, Context Processors, Template Tags, Seed Command
│   ├── views.py
│   ├── context_processors.py
│   ├── templatetags/
│   │   └── portal_tags.py
│   └── management/commands/
│       └── seed_portal.py
├── static/
│   ├── css/portal.css      # SaaS Design System (Navy, White & Fresh Teal Palette)
│   └── js/portal.js        # Vanilla JS Quiz Timer, Dynamic Skill Row Adder
├── templates/              # Production-grade Django HTML5 Templates
│   ├── base.html
│   ├── core/
│   ├── accounts/
│   ├── skills/
│   ├── opportunities/
│   ├── applications/
│   ├── credentials/
│   ├── collaborations/
│   └── analytics/
├── manage.py
├── requirements.txt
└── README.md
```
