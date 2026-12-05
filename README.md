# ⚡ Autonomous IT Incident Triage & Runbook Execution Agent

**Hyperion 2026 | Problem Statement 2.1**

An AI-powered IT operations agent that detects, analyses, diagnoses, and resolves infrastructure incidents through automated runbook execution.

## 🚀 Overview

IT operations teams spend significant time manually investigating server failures, analysing logs, identifying root causes, and resolving recurring incidents.

Our solution aims to automate this process using an intelligent AI agent that monitors infrastructure, classifies incidents, selects appropriate recovery procedures, executes safe actions, and verifies resolution.

Unlike traditional monitoring systems that simply generate alerts, our agent focuses on **end-to-end incident resolution and automated recovery**.

## Installation

```powershell
# 1. Install all Python dependencies (backend + ai-agent) from the root folder
Set-Location d:\Programs\HealtrixOps
pip install -r requirements.txt

# 2. Install frontend Node.js dependencies
Set-Location d:\Programs\HealtrixOps\frontend
npm install
```

## 🎯 Key Features

- **Real-Time Monitoring:** Monitor CPU usage, memory consumption, server health, and application status.
- **Intelligent Incident Classification:** Categorize incoming incidents based on their nature and severity.
- **Root Cause Analysis:** Analyse system logs and identify potential causes of failures.
- **Automated Runbook Execution:** Select and execute predefined recovery procedures.
- **Self-Healing Infrastructure:** Automatically recover from supported infrastructure failures.
- **Human-in-the-Loop Approval:** Require administrator authorization for high-risk operations.
- **Resolution Verification:** Check whether recovery actions actually resolve the incident.
- **Automated Ticket Management:** Maintain incident status and resolution information.
- **Audit Logging:** Record decisions, execution history, and recovery actions.
- **Analytics Dashboard:** Visualize incidents, system health, and resolution statistics.

## ⚙️ System Workflow

```mermaid
flowchart TD
    A[Infrastructure Monitoring] --> B[Incident Detection]
    B --> C[AI Incident Analysis]
    C --> D[Root Cause Diagnosis]
    D --> E[Runbook Selection]
    E --> F{Risk Assessment}
    F -->|Low Risk| G[Automated Execution]
    F -->|High Risk| H[Admin Approval]
    H --> G
    G --> I[Recovery Verification]
    I --> J{Resolved?}
    J -->|Yes| K[Update Ticket]
    J -->|No| L[Escalate Incident]
    L --> K
    K --> M[Audit Logs & Analytics]
```

## 🧪 Live Demo Scenarios

The MVP focuses on three controlled infrastructure incidents.

| Scenario | Expected AI Response |
|---|---|
| Server Down | Detect failure and execute an approved restart procedure |
| High CPU Usage | Identify resource-intensive processes and perform controlled recovery |
| Database Failure | Diagnose connectivity issues, execute recovery procedures, and verify connectivity |

The MVP runs natively on Windows. Recovery demonstrations use disposable fixtures or in-process simulation. CPU-001 and DB-001 do not support real execution.

## 🛠️ Technology Stack

| Component | Technology |
|---|---|
| Frontend | React.js, Tailwind CSS |
| Backend | Python, FastAPI |
| AI Integration | Gemini API / Groq API |
| Database | SQLite |
| System Monitoring | Python Psutil |
| Local runtime | Windows, Vite (5173), FastAPI (8000), and AI agent (8001) |
| Real-Time Communication | WebSockets |
| Analytics | Recharts |
| Runbook Engine | JSON-based knowledge base |

## 🏗️ Proposed Architecture

The system consists of five major components:

1. **Monitoring Engine:** Collects infrastructure metrics and detects abnormal conditions.
2. **AI Decision Engine:** Analyses incidents, classifies severity, and determines recovery procedures.
3. **Runbook Execution Engine:** Executes predefined actions with risk-based authorization.
4. **Verification Engine:** Checks system health after recovery attempts.
5. **Management Dashboard:** Displays incidents, execution history, ticket status, and analytics.

## 🔐 Security & Reliability

Security is a core part of the system design.

- Restrict recovery to validated runbooks and trusted targets. The demo uses isolated fixtures.
- Use predefined and validated runbooks instead of unrestricted AI-generated shell commands.
- Implement approval mechanisms for high-risk operations.
- Maintain execution logs and audit trails.
- Validate recovery results before marking incidents as resolved.
- Provide a rule-based fallback when external AI APIs are unavailable.

## 📁 Project Structure

Proposed repository organization:

```text
Hyperion-2026/
│
├── frontend/
│   ├── src/
│   └── package.json
│
├── backend/
│   ├── main.py
│   ├── routes/
│   ├── services/
│   └── requirements.txt
│
├── ai-agent/
│   ├── incident_analyzer.py
│   └── decision_engine.py
│
├── runbooks/
│   ├── server_down.json
│   ├── high_cpu.json
│   └── database_failure.json
│
├── monitoring/
│   └── monitor.py
│
├── docker/
│   └── docker-compose.yml
│
├── database/
│
├── docs/
│
└── README.md
```

*The directory structure is a proposed organization and should be updated to match the actual implementation.*

## 🚦 Development Roadmap

- [x] Infrastructure monitoring and incident detection
- [x] Backend APIs and database integration
- [x] AI-powered incident classification
- [x] Root cause analysis
- [x] JSON-based runbook engine
- [x] Controlled automated recovery
- [x] Human approval workflow
- [x] Post-recovery verification
- [x] Automated ticket updates
- [x] Interactive analytics dashboard
- [x] Native Windows demo environment
- [x] Testing and security validation

## 🎯 Project Objective

Build a functional AI-driven IT operations agent capable of reducing manual incident response effort through intelligent diagnosis, controlled automation, and verified recovery.

## 🏆 Our USP

**We don't just detect IT problems. We autonomously diagnose, resolve, and verify them.**

---

**Event:** HYPERION 2026  
**Problem Statement:** PS 2.1  
**Project:** Autonomous IT Incident Triage & Runbook Execution Agent  
**Category:** Agentic AI | IT Automation | Cybersecurity 


## Team contributions

- **arjunpal-007** developed the React operations dashboard, navigation, visualizations, incident and monitoring interfaces, and the Copilot experience and its supporting chat implementation.
- **TheX-23** developed the FastAPI backend, database integrations and migrations, monitoring and incident detection, AI diagnostics, role-based access, and the runbook approval, execution, verification, and ticket workflows.
- The integration combines the dashboard and live backend contracts for testing, regression fixes, and the hackathon demonstration.
