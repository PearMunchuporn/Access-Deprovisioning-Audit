**<h1>Overall Project</h1>**


**<h2>About Project</h2>**

This project focuses on Information Technology General Controls (ITGC) and uses a rule-based approach to audit the deprovisioning of Identity and Access Management (IAM) accounts for terminated employees.

The project supposed to be auditing firm which audit client companies for ITGC 

The system evaluates account deprovisioning results as **Pass, Fail, or Review**, with flags assigned based on specific conditions. It also generates audit findings when evidence related to employee account revocation is inconsistent.

The LLM will be implemented when read ticket closure note that identify the granted system 

The LLM will be implemented when read ticket closure note that identify system **VPN, Email, SSO (Single Sign-On), Active Directory (AD), etc** 

Result from LLM will be compared with the ruled-based

**<h2>Project Limitations and Disclaimer</h2>**

<ul>

<li>This project aim for creating profolio only not implemented on the real production</li>
<br>

<li>This project can run audit when upload specified format files with artificial data only</li>

<br>

<li>This project can run audit when upload specified format SQL files with artificial data</li>

<br>

<li>This project imitates access authorization by session which supposed this company has own authorization system for employees then have no registration system
</li>

<br>

<li>Due to the project determine required columns input files then cannot be implemented the real job</li>

</ul>


**<h2>How to Run Project</h2>**

<h3>1. Prerequisites</h3>

<ul>
<li>Docker Desktop</li>
<li>Python 3.11+</li>
<li>Node.js 18+</li>
<li>Ollama (optional, only for AI summaries): 
  
  ```PowerShell 
ollama pull qwen3:1.7b
```

  <a href="https://ollama.com/">https://ollama.com/</a></li>
<li>npm</li>
<li>PostgreSQL</li>
</ul>


<h3>2. Set up .env </h3>
frontend/.env

http://127.0.0.1:8000/docs for FastApi

```VITE_API_BASE_URL=http://127.0.0.1:8000```

<br>

root project

```JavaScript

DB_HOST=localhost
DB_PORT=5434
DB_NAME=iam_audit_db
DB_USER=audit_user
DB_PASSWORD=you can set password
SESSION_SECRET=you can set session secret
LLM_SUMMARY_ENABLED=true
```

<h3>3. Start PostgreSQL in Docker</h3>

run in PowerShell

```PowerShell
docker compose up -d
docker ps
```

<br>

or
file docker-compose.yaml
<br>
<u>Click Run All Services</u>
<br>

Or if database server cannot be create you can create in pgAdmin 4

1. Right Click Servers Select Register and Server...

<br>

2. input name (you can set anything but recommend to related project name)

<br>

3. Click menu tap Connection

<br>

4. Set host: 127.0.0.1 
<br>Set port: 5434
<br> Set Maintainance Database: iam_audit_db (same as DB_NAME in env and docker-compose)
<br>
Set Username: audit_user (same as DB_USER in env  and docker-compose)
<br>
Set Password: must same as env and docker-compose
<br>
Save password on
<br>

5. Click Save button
<br>
6. Server will be created

<h3>4. Create the tables and seed data (first time only)</h3>

<b>username can be changed if you set different</b>

iam_audit_postgres must be same as container name in docker-compose and env

<br>
audit_user must be same as username in db and env and docker-compose 
<br>
iam_audit_db must be same in env and docker-compose 
<br>


```PowerShell
Get-Content create_tables.sql  | docker exec -i iam_audit_postgres psql -U audit_user -d iam_audit_db
Get-Content add_audit_results.sql | docker exec -i iam_audit_postgres psql -U audit_user -d iam_audit_db
Get-Content seed_data.sql  | docker exec -i iam_audit_postgres psql -U audit_user -d iam_audit_db
```

<h3>5. Check it worked</h3>

```PowerShell
docker exec -it iam_audit_postgres psql -U audit_user -d iam_audit_db -c 'SELECT * FROM "Auditors";'
```

<h3>6. Run Backend</h3>

in terminal
```PowerShell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cd backend
uvicorn src.api:app --reload --host 127.0.0.1 --port 8000 

```

<h3>7. Run Fronted</h3>


```PowerShell
cd frontend
npm install
npm run dev
```

<h3>8. Change Auth Session</h3>
When run fronted successfully you will see auditor name on top-right page this is worked for my auth session system, If you want to change auditor please check and search AuditorID in database and search ID in vs code search or (Ctrl+Shift+F) to change to be another


<h3>8. Test Input File</h3>

from path file Project_Name/Sample_Data

<h4>If you have inquiries please contact me via email <a href="munchuporn.munchukool@gmail.com" target="_blank">Email</a> or LinkedId <a href="https://www.linkedin.com/in/munchuporn-munchukool/" target="_blank">LinkedIn</a></h4>

