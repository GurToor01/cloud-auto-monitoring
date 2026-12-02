"""
aws_helper.py
Handles AWS EC2 and CloudWatch API calls using Boto3.
Falls back to sample mock instances when USE_AWS=false so the project
can be tested locally before deploying to AWS.
"""

from datetime import datetime, timedelta, timezone
import boto3


# Sample instances used only in Local Demo Mode (USE_AWS=false)
MOCK_INSTANCES = [
    {
        "id": "i-0a1b2c3d4e5f0001",
        "name": "lab-web-server",
        "type": "t2.micro",
        "state": "running",
        "cpu": 1.6,
        "protected": False,
    },
    {
        "id": "i-0a1b2c3d4e5f0002",
        "name": "python-worker-node",
        "type": "t2.micro",
        "state": "running",
        "cpu": 32.4,
        "protected": False,
    },
    {
        "id": "i-0a1b2c3d4e5f0003",
        "name": "monitor-dashboard-host",
        "type": "t2.micro",
        "state": "running",
        "cpu": 3.8,
        "protected": True,  # Simulates AutoShutdown=false tag
    },
    {
        "id": "i-0a1b2c3d4e5f0004",
        "name": "staging-test-vm",
        "type": "t2.micro",
        "state": "stopped",
        "cpu": 0.0,
        "protected": False,
    },
]


def get_aws_clients(region):
    """Create and return AWS EC2 and CloudWatch boto3 clients."""
    ec2_client = boto3.client("ec2", region_name=region)
    cw_client = boto3.client("cloudwatch", region_name=region)
    return ec2_client, cw_client


def fetch_avg_cpu(cw_client, instance_id, lookback_minutes):
    """
    Query AWS CloudWatch for average CPUUtilization of an EC2 instance
    over the last `lookback_minutes` minutes.
    """
    end_time = datetime.now(timezone.utc)
    start_time = end_time - timedelta(minutes=lookback_minutes)

    response = cw_client.get_metric_statistics(
        Namespace="AWS/EC2",
        MetricName="CPUUtilization",
        Dimensions=[{"Name": "InstanceId", "Value": instance_id}],
        StartTime=start_time,
        EndTime=end_time,
        Period=300,  # 5-minute standard CloudWatch metric period
        Statistics=["Average"],
    )

    datapoints = response.get("Datapoints", [])
    if not datapoints:
        return None  # Metrics are still being collected

    avg_cpu = sum(point["Average"] for point in datapoints) / len(datapoints)
    return round(avg_cpu, 2)


def get_instances(use_aws, region, lookback_minutes):
    """Return a list of all non-terminated EC2 instances with CPU metrics."""
    if not use_aws:
        return MOCK_INSTANCES

    ec2_client, cw_client = get_aws_clients(region)
    instances_list = []

    response = ec2_client.describe_instances()
    for reservation in response.get("Reservations", []):
        for inst in reservation.get("Instances", []):
            state = inst["State"]["Name"]
            if state == "terminated":
                continue

            # Read tags (Name and AutoShutdown protection flag)
            tags = {tag["Key"]: tag["Value"] for tag in inst.get("Tags", [])}
            name = tags.get("Name", "Unnamed Instance")
            is_protected = tags.get("AutoShutdown", "true").lower() == "false"

            # Only fetch CPU utilization if the instance is currently running
            cpu_usage = None
            if state == "running":
                cpu_usage = fetch_avg_cpu(
                    cw_client, inst["InstanceId"], lookback_minutes
                )

            instances_list.append({
                "id": inst["InstanceId"],
                "name": name,
                "type": inst["InstanceType"],
                "state": state,
                "cpu": cpu_usage,
                "protected": is_protected,
            })

    return instances_list


def stop_ec2_instance(use_aws, region, instance_id):
    """Stop an EC2 instance (or update mock state in Demo Mode)."""
    if not use_aws:
        for inst in MOCK_INSTANCES:
            if inst["id"] == instance_id:
                inst["state"] = "stopped"
                inst["cpu"] = 0.0
        return

    ec2_client, _ = get_aws_clients(region)
    ec2_client.stop_instances(InstanceIds=[instance_id])


def start_ec2_instance(use_aws, region, instance_id):
    """Start an EC2 instance (or update mock state in Demo Mode)."""
    if not use_aws:
        for inst in MOCK_INSTANCES:
            if inst["id"] == instance_id:
                inst["state"] = "running"
                inst["cpu"] = 2.1
        return

    ec2_client, _ = get_aws_clients(region)
    ec2_client.start_instances(InstanceIds=[instance_id])
