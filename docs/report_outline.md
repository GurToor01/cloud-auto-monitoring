# UCS531 Project Report Blueprint (Max 5 Pages)

Use 11pt Calibri/Times New Roman, 1.15 line spacing, and 1-inch margins.

## Page 1 — Title, Abstract, Problem Statement & Objectives
* Project Title: **CloudWatch Guard: Automated Cloud Resource Monitoring and Idle Instance Auto-Shutdown System**
* Course: UCS531 – Cloud Computing | Team Members & Roll Numbers
* Abstract (~100 words)
* Problem Statement (pay-as-you-go waste from forgotten idle EC2 instances)
* 4 Bulleted Objectives

## Page 2 — System Architecture & Cloud Services Used
* Insert the System Architecture Diagram
* Brief table of cloud components:
  * **AWS EC2:** Hosts the dashboard server and target virtual machines
  * **AWS CloudWatch:** Collects 5-minute `CPUUtilization` metrics
  * **AWS IAM:** Enforces least-privilege programmatic access (`aws_iam_policy.json`)
  * **Python Flask + Boto3:** Lightweight control plane and REST API

## Page 3 — Implementation Details
* Explain `aws_helper.py` (`get_metric_statistics`, `describe_instances`, `stop_instances`)
* Explain tag-based safety (`AutoShutdown=false`)
* Explain background scheduler thread vs. manual trigger
* Include one short code snippet of `run_idle_check()` from `app.py`

## Page 4 — Working Implementation & Screenshots
Include 4 clear labeled screenshots:
1. Live dashboard showing running EC2 instances and CloudWatch CPU percentages
2. AWS EC2 Console showing `idle-test-vm` in `Running` state
3. Dashboard after clicking **Run Idle Check Now** (showing the Activity Log entry)
4. AWS EC2 Console refreshed showing `idle-test-vm` in `Stopped` state while `monitor-host` remains `Running`

## Page 5 — Testing, Cost Impact & Conclusion
### Sample Test Cases
| Test Case | Scenario | Expected Result | Status |
| :--- | :--- | :--- | :--- |
| TC-01 | Unprotected VM with CPU < 5% | Instance automatically stopped and logged | Pass |
| TC-02 | Active VM with CPU >= 5% | Instance remains running | Pass |
| TC-03 | Protected VM (`AutoShutdown=false`) with CPU < 5% | Skipped by auto-shutdown | Pass |
| TC-04 | Manual Start / Stop button click | EC2 state updates in AWS Console | Pass |

* **Cost Impact:** Stopping one idle `t2.micro` instance for 16 unused hours/day saves ~480 instance-hours/month (~67% runtime reduction).
* **Future Scope:** AWS SNS email alerts on shutdown, scheduled start/stop calendars, multi-region support.
* **References:** AWS EC2 Documentation, AWS CloudWatch Metrics Guide, Boto3 SDK Docs.
