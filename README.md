# CloudWatch Guard — Cloud Monitoring & Auto-Shutdown Tool

A clean, lightweight cloud management application built for **UCS531 (Cloud Computing)** that monitors AWS EC2 CPU utilization through **AWS CloudWatch** and automatically shuts down idle virtual machines to prevent unnecessary cloud charges.

## Team Members
* **Member 1 Name** — Roll No. 1024030488
* **Member 2 Name** — Roll No. 1024030495
* **Member 3 Name** — Roll No. 1024030480

---

## System Architecture

```mermaid
flowchart LR
    UI["Web Dashboard<br/>(HTML, CSS, JS)"] <-->|HTTP / JSON| API["Flask Backend<br/>(Python + Boto3 + Scheduler)"]
    API --> LOG[("Activity Log<br/>(activity_log.json)")]

    subgraph AWS ["AWS Cloud Platform (Free Tier)"]
        IAM["AWS IAM<br/>(Least-Privilege Policy)"] -.-> API
        CW["AWS CloudWatch<br/>(CPUUtilization Metrics)"] -->|Fetch CPU Metrics| API
        API -->|Describe / Start / Stop| EC2["AWS EC2 Instances<br/>(t2.micro / t3.micro)"]
    end
```

---

## Key Features
* **Live EC2 Discovery:** Lists all EC2 instances, types, and live states via AWS `boto3`.
* **CloudWatch CPU Monitoring:** Fetches average `CPUUtilization` over a user-defined time window.
* **Automated Idle Shutdown:** Background scheduler stops idle instances that stay below the configured CPU threshold.
* **Tag-Based Protection:** Instances tagged with `AutoShutdown=false` are automatically skipped (protects the dashboard host itself).
* **Manual Control & Audit Trail:** One-click Start/Stop buttons, instant "Run Idle Check Now" sweep for live demos, and a timestamped activity log.
* **Built-in Demo Mode:** Works locally out of the box (`USE_AWS=false`) before connecting AWS credentials.

---

## Project Structure

```text
cloudwatch-guard/
├── app.py                  # Flask REST API + background auto-shutdown thread
├── aws_helper.py           # AWS Boto3 EC2/CloudWatch functions + Demo Mode data
├── requirements.txt        # Python dependencies
├── aws_iam_policy.json     # Least-privilege IAM policy template
├── .env.example            # Environment variable template
├── .gitignore              # Prevents committing secrets or virtual environments
├── README.md               # Project documentation
├── templates/
│   └── index.html          # Dashboard UI
├── static/
│   ├── style.css           # Dashboard styling
│   └── script.js           # Frontend AJAX & UI logic
└── docs/
    ├── architecture.mmd    # Editable Mermaid diagram source
    └── report_outline.md   # 5-page report structure & test cases
```

---

## Quick Start (Local Demo Mode)

```bash
# 1. Open the extracted project folder
cd cloudwatch-guard

# 2. Create and activate a virtual environment
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the application (uses Demo Mode by default)
python app.py
```

Open **http://127.0.0.1:5000** in your browser. Try clicking **Run Idle Check Now** to see `lab-web-server` (1.6% CPU) get stopped automatically while `monitor-dashboard-host` (Protected) and `python-worker-node` (32.4% CPU) stay running!

---

## Deploying to AWS (Free Tier)

1. **Create an IAM User** in AWS Console and attach a custom policy using `aws_iam_policy.json`. Generate an Access Key and Secret Key.
2. **Launch Two Ubuntu `t2.micro` / `t3.micro` Instances** in `ap-south-1` (Mumbai):
   * `monitor-host`: Add tag `AutoShutdown = false` and open inbound TCP ports `22` and `5000` in its Security Group.
   * `idle-test-vm`: Leave without the protection tag so it can be auto-shutdown during your demo.
3. **Upload / Clone Repo on `monitor-host`**, edit `.env` to set `USE_AWS=true` and your IAM credentials, then start the server:
   ```bash
   nohup python3 app.py > app.log 2>&1 &
   ```
4. Visit `http://<monitor-host-public-ip>:5000` to demonstrate live AWS EC2 monitoring and automatic shutdown.
