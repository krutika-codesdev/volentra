# Volentra — AI-Powered Volunteer–NGO Matching Platform

Volentra is an AI-powered platform designed to connect volunteers with non-governmental organizations (NGOs) through intelligent opportunity matching. It helps volunteers discover opportunities aligned with their skills, interests, location and availability while enabling NGOs to manage opportunities, review applications and track volunteer contributions.

## 1. Problem Statement

Volunteers often struggle to find opportunities that align with their skills, interests and schedules. At the same time, NGOs face challenges identifying suitable volunteers and managing applications and contributions efficiently.

Volentra addresses these challenges through a centralized platform that simplifies volunteer discovery, application management and impact tracking using AI-assisted matching.

## 2. Objectives

- Connect volunteers with relevant NGO opportunities.
- Improve opportunity discovery through AI-assisted recommendations.
- Simplify volunteer and NGO profile management.
- Streamline application submission and review.
- Track and verify volunteer contributions.
- Provide insights into participation and community impact.

## 3. Key Features

### Volunteer Portal
- Volunteer registration and profile management.
- Add and update skills, interests, location and availability.
- Discover and explore volunteer opportunities.
- AI-powered opportunity recommendations.
- Submit applications and track their status.
- Record volunteer contributions.

### NGO Portal
- NGO registration and profile management.
- Create and manage volunteer opportunities.
- View and review volunteer applications.
- Accept or reject applications.
- Review and verify volunteer contributions.

### AI-Powered Matching
- Matches volunteer profiles with available opportunities.
- Uses TF-IDF vectorization and cosine similarity.
- Considers skills, interests, opportunity descriptions and NGO causes.
- Incorporates location and availability compatibility.
- Provides ranked recommendations with match explanations.

### Impact Dashboard
- Displays registered volunteers and partner NGOs.
- Tracks published opportunities.
- Summarizes completed volunteer hours.
- Provides application and contribution insights.

## 4. Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application logic |
| Streamlit | User interface and navigation |
| SQLite | Database management |
| Scikit-learn | TF-IDF and cosine similarity |
| Pandas | Data handling |
| Altair | Data visualization |
| Pytest | Automated testing |

## 5. AI Matching Methodology

Volentra uses a content-based matching approach to recommend volunteer opportunities.

### Step 1: Text Processing

Volunteer skills and interests are compared with opportunity information, including:
- Opportunity title
- Description
- Required skills
- NGO cause

### Step 2: TF-IDF Vectorization

Term Frequency–Inverse Document Frequency (TF-IDF) converts textual information into numerical vectors. The implementation uses unigrams and bigrams and removes English stop words.

### Step 3: Cosine Similarity

Cosine similarity measures the similarity between the volunteer profile and each opportunity's textual representation.

### Step 4: Weighted Matching Score

The final score combines three compatibility measures:

| Matching Component | Weight |
|---|---:|
| Text similarity | 70% |
| Location compatibility | 15% |
| Availability compatibility | 15% |

**Formula:**

`Final Score = (0.70 × Text Similarity) + (0.15 × Location Compatibility) + (0.15 × Availability Compatibility)`

Location and availability compatibility use Jaccard word-overlap similarity. Remote opportunities are treated as compatible with any location, while flexible opportunities are treated as compatible with any availability. Missing compatibility information receives a neutral score.

The resulting match score is expressed as a percentage. It represents a weighted similarity score, not the probability that a volunteer is suitable for an opportunity.

## 6. Project Structure

```text
volentra/
│
├── .streamlit/
│   └── config.toml
│
├── ai/
│   └── matching_engine.py
│
├── backend/
│   ├── application_service.py
│   └── contribution_service.py
│
├── data/
│   ├── ngos.csv
│   ├── opportunities.csv
│   └── volunteers.csv
│
├── database/
│   ├── app.db
│   ├── db.py
│   └── schema.sql
│
├── pages/
│   ├── dashboard.py
│   ├── ngo.py
│   └── volunteer.py
│
├── tests/
│   ├── test_matching.py
│   ├── test_matching_features.py
│   └── test_ui_theme.py
│
├── ui/
│   ├── theme.py
│   └── __init__.py
│
├── app.py
├── requirements.txt
├── README.md
└── LICENSE
```

## 7. Database Architecture

Volentra uses SQLite for persistent application data.

The database contains the following core entities:

| Table | Description |
|---|---|
| volunteers | Volunteer profiles and personal preferences |
| ngos | NGO profiles and organizational information |
| opportunities | Volunteer opportunities published by NGOs |
| applications | Volunteer applications and their statuses |
| contributions | Submitted and verified volunteer contributions |
| application_metadata | Application timestamps and additional notes |

### Database Relationships

- An NGO can publish multiple opportunities.
- A volunteer can submit applications to multiple opportunities.
- An opportunity can receive applications from multiple volunteers.
- An application can have one contribution record.
- Application metadata is associated with an application.

Foreign key constraints, uniqueness constraints and database triggers help maintain data integrity.

## 8. Installation and Setup

### Prerequisites

- Python installed on your system.
- Git.
- A terminal or command prompt.

### Step 1: Clone the Repository

```bash
git clone https://github.com/krutika-codesdev/volentra.git
cd volentra
```

### Step 2: Create a Virtual Environment

Windows:

```powershell
python -m venv .venv
.venv\Scripts\activate
```

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Step 3: Install Dependencies

```bash
python -m pip install -r requirements.txt
```

## 9. Database Initialisation

Initialize the SQLite database using:

```bash
python -m database.db
```

The initialization process creates the required tables, constraints and triggers if they do not already exist.

**Note:** The application also initializes the database automatically when the home page loads. Existing database records should be preserved when initializing an existing installation.

## 10. Run the Application

Start the Streamlit application using:

```bash
python -m streamlit run app.py
```

Open the local application in your browser:

```text
http://localhost:8501
```

The home page provides navigation to the Volunteer Portal, NGO Portal and Impact Dashboard.

## 11. Running Automated Tests

Run the project's automated test suite using:

```bash
python -m pytest -v
```

The existing tests cover:
- SQLite row compatibility and NGO cause matching.
- Remote opportunity compatibility.
- Flexible availability matching.
- Matching based on volunteer interests and NGO causes.
- Missing profile information.
- Opportunity ranking.
- Result limits and match score validation.


## 12. Team Members and Contributions

**Group: C-1**

| S. No. | Name | SRN | Responsibility |
|---:|---|---|---|
| 1 | MARUTHI L | R25EF141 | Volunteer and NGO Portals |
| 2 | KARTHIK K S | DCET2600471 | Database Architecture and ER Diagram |
| 3 | KASHYAP KUMAR M GHATKE | DCET2600465 | Application Workflow and Impact Dashboard |
| 4 | JYOTHIKA S ANGADI | R25EM038 | AI Matching and Testing |
| 5 | KRUTIKA P MOHANTY | R25EQ036 | Team Lead, Project Proposal, README and Documentation Integration |


## 13. Future Scope

- Public cloud deployment with reliable persistent database storage.
- Enhanced recommendation models and additional matching factors.
- Notifications for application status changes.
- Advanced NGO analytics and impact reports.
- Expanded volunteer opportunity discovery and filtering.
- Improved accessibility and user experience.

## 14. Repository

**GitHub:** https://github.com/krutika-codesdev/volentra

**Project:** Volentra — AI-Powered Volunteer–NGO Matching Platform

---

*Developed as an academic project focused on applying AI-assisted matching to improve volunteer engagement and NGO collaboration.*
