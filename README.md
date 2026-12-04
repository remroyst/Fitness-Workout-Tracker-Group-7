# FitNut — Fitness and Nutrition Tracking Application
Georgia State University | CSC 4350 Software Engineering | Group 7
## Project Overview
FitNut is a web-based fitness and nutrition tracking application designed to help users manage their health and wellness activities through a centralized platform.
The application supports food logging, activity tracking, sleep tracking, fitness goals, personal records, social interactions, and AI-assisted planning.
## Key Features

- User registration and authentication
- Food and nutrition logging
- Physical activity and workout tracking
- Sleep tracking
- Summary dashboard and goal monitoring
- Fitness goals and reminders
- Body measurements and personal records
- Exercise and recipe libraries
- Social networking and community functionality
- AI-assisted meal planning
- AI-assisted workout planning
- AI nutrition recommendations

## Technology Stack

- **Frontend:** HTML, CSS, JavaScript, Jinja
- **Backend:** Python, Flask
- **Database:** MySQL
- **AI Integration:** Google Gemini API
- **Deployment:** Railway
- **Version Control:** GitHub
- **Containerization:** Docker
- **Production Server:** Gunicorn

## Installation and Setup

### Prerequisites

- Python
- MySQL Server
- Git
- Required Python dependencies listed in `FitNut/requirements.txt`

### Local Setup (Windows)

1.	Clone or download the GitHub repository.
2.	Open PowerShell.
3.	Navigate to the FitNut directory.
4.	Run the database setup script:
.\scripts\setup-mysql.ps1
5.	Start the application:
.\scripts\run.ps1
6.	Open http://127.0.0.1:5000 in a browser.
For additional local setup instructions, refer to FitNut/README.md.
## Database
FitNut uses MySQL to manage application data.
The final repository defines 29 database tables supporting user accounts, food and activity records, sleep tracking, goals, reminders, social interactions, recipes, and AI-generated content.
Database definitions are located in:
-	FitNut/database/schema.sql
-	FitNut/database/other-tables.sql
-	FitNut/database/ai-tables.sql
## AI Integration
FitNut integrates the Google Gemini API to provide personalized meal plans, workout plans, and nutrition recommendations.
The application uses environment variables for configuration, including:
-	GEMINI_API_KEY
-	GEMINI_MODEL

Database connection settings are also configured through environment variables.
API keys, database passwords, and other credentials must not be committed to the repository.
## Deployment
The application is deployed on Railway.
Application URL: https://fitnut.up.railway.app/
## Project Team
- Frank Eson
-	Priyansh Ratnala
-	Rebecca Royster
-	Tyler Simon
-	Hamza Yassin

- **Course:** CSC 4350 — Software Engineering
- **Institution:** Georgia State University
- **Semester:** Fall 2026
