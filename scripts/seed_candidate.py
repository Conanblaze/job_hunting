"""
Seed script – creates the initial candidate profile in candidates.csv.
Run: python scripts/seed_candidate.py
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import json
from app.repositories.repositories import CandidateRepository

CANDIDATE_CV = """
DEEPAK SONI
 Problem Solver, Quick Learner, Team Player	https://www.linkedin.com/in/deepak-soni-35b5bb149/
Address :- Hisar, Haryana, India 
Cell Number :- +91 9991224012  
Email :- Deepakroda7@gmail.com 

# Objective          
To work as a Software Engineer applying my knowledge in the field of developing, designing, and maintenance to cater to the specific needs of the people. I wish to work in a team of motivated individuals who wish to work towards the advancement of the company and Team.
# Skills
Programming Language: C#	Database Used: Microsoft SQL Server
.Net & .Net Core Sub Framework: WCF, WPF, Win Forms, ASP.NET MVC, ASP.NET Core Web API, .Net 4.7, .Net 3.5, .Net 6, .Net 7, .Net 8	Tools used: Visual Studio,  Postman, Jira, Confluence, Azure Board, SQL Server Management Studio (SSMS) & SQL Profiler, DBeaver
Version Control System: TFS, GitHub, GitLab and Knowledge of (Git History and Git Blame)	CI/CD Pipeline Tools used: TeamCity, GitHub Actions, Azure DevOps, Octopus
Other Skills: Debugging, Integration Testing, Troubleshooting, Communication, LINQ, Entity Framework, ADO.NET, XML, JSON, MVVM Model, RESTful Web Services, REST APIs, API Development, Microservices, test driven development, AWS EC2 Machine, Angular, Lambda, S3 Bucket, scrum, code review

# Experience (5 Year)
Software Development Engineer 2| S&P Global
NOV 2024 – CURRENT
Conduct research, devise designs, and compose new programs aimed at enhancing both current and emerging software, achieved through analysis and identification of areas suitable for modifications.
Work Summary:
•	Currently working on backend .Net core web API, console application and Xunit framework with Microsoft SQL Server as database
•	Experience in Creating, Modifying, and Maintaining new and existing functionality
•	For source code repository and continuous integration using Gitlab
•	Using Octopus for continuous deployment on AWS EC2 machines, also consuming AWS S3 bucket and Lambda
Software Engineer| Nirvana Solutions
DEC 2023 – NOV 2024
Work Summary:
•	Currently working on WPF and WCF based Software Development with Microsoft SQL Server as database
•	Implemented Unit Testing Xunit with MOQ – mocking library on core logic. 
•	Using Azure DevOps for versioning and maintaining task, sprint and Continuous integration using Team City
•	Done Memory profiling and CPU profiling, created documentation, Caching 
Software Engineer| Johnson Controls India private Ltd.
MAY 2022 – DEC 2023
Work Summary:
•	As a C# Back-end Developer involved in tasks related to Windows Presentation Foundation (WPF) and Windows Communication Foundation (WCF) service.
•	Worked on a .Net core web API application’s front-end and back-end 
•	Engaged in the utilization of a solution versioning control tool on GitHub
•	Participated in the development of library packages (DLLs) and utilized GitHub actions to release these packages on GitHub.




Engineer Trainee| MothersonSumi INfotech & Design Ltd. (MIND)
JAN 2021 – MAY 2022 
Work Summary:
•	C# Back-end Developer in ASP.NET (Web & MVC application)
•	Worked on Solution versioning control tools as Azure DevOps and TFS
•	In RDBMS worked on MS SQL SERVER
•	Proficient in all phases of the Software Development Life Cycle (SDLC) 
•	Skilled in Agile development methodologies and have practical experience with Jira.
•	Familiarity with Microsoft Excel and creating Excel Dashboards.
•	Possess knowledge of the Object-Oriented Programming (OOPS) concepts, Data Structures
•	Coding principles, Programming, Software Development, Software Architecture and Design Patterns.
# Education
University - Guru Jambheshwar University of Sci. & Tech. 
B. TECH in Information Technology | 2016 – 2020 [Degree in First Division with 7.46 CGPA]
Speak, Read, Write Language | English, Deutsch (A2), Hindi (Native)
# Project Information
•	Regression, Notification Service – (C# - .Net Core, Console, Xunit and MS SQL Server, AWS)
Regression is application which we run every day using octopus run books to check the change made by developers on previous day is not breaking any snack (a configuration for client) for less bug in production
Notification Services Send the email reports to client of their last two days’ activities related to Report submission for regulation checks.
•	Prana – (C# - WPF, Windows Form, WCF, Xunit and MS SQL Server)
Prana is tool for doing Trading on different stocks exchanges, Maintaining and generating reports for the different portfolios and accounts on stock exchanges.
•	KIMS – (C# & Typescript - .Net Core Web API and Angular)
Kantech Inventory Management System is web application to manage multiple inventory and to request and approve tickets raised for device allocation.
•	Kantech Doorbell –( C# - .Net Core WCF )
This application enables Tenants of a building to interact with visitors, whether they are guests or delivery personnel. A tablet at the entrance displays a QR code, which, when scanned, provides a list of tenants in the building. Visitors can then initiate voice or video calls with the residents to communicate and request door access.
•	EntrapassWeb – (C# - WPF and WCF)
EntrapassWeb is a robust suite of high performance software that allows customers to design & operate any number of doors where card access is required - securely, quickly & efficiently. Also video monitoring, controller configuration and much more.
•	CIRES and GCIRES - (C# - ASP.Net MVC and MS SQL Server)
“Concern & Incident Reporting System” used for maintaining all the issue occurred in vehicle reported by user to identify the cause of problem so responsible department can handle.
"""

def seed():
    print("1. Seed started")

    print("2. Creating repository")
    repo = CandidateRepository()

    print("3. Repository created")

    print("4. Before repo.create")
    row = repo.create({
        "name": "Deepak Soni",
        "email": "deepakroda7@gmail.com",
        "phone": "+91-9991224012",
        "location": "India, Germany",
        "linkedin_url": "https://www.linkedin.com/in/deepak-soni-35b5bb149/",
        "github_url": "https://github.com/deepak-sharma",
        "cv_text": CANDIDATE_CV,
        "skills_json": json.dumps([
            ".NET Core", "C#", "ASP.NET Web API", "SQL Server",
            "PostgreSQL", "Redis", "AWS", "Docker", "Microservices",
            "Entity Framework Core", "xUnit", "RabbitMQ", "GitHub Actions",
        ]),
        "experience_years": 5,
        "target_roles_json": json.dumps([
            "Backend Developer", "Senior .NET Developer",
            "Software Engineer", "API Developer",
        ]),
        "target_locations_json": json.dumps([
            "Gurgaon", "Gurugram", "Remote", "Bangalore", "Hyderabad","Berlin","Munich","hamburg"
        ]),
    })
    print(f"✅ Candidate '{row['name']}' created with ID: {row['id']}")
    print(f"   Saved to: data/candidates.csv")

if __name__ == "__main__":
    seed()
