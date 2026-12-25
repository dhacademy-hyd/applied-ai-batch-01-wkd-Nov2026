"""Provision a single disposable classroom lab with the active AWS profile."""

import os
import sys
import json
import time
import secrets
import subprocess
import tarfile
import hashlib
import tempfile
from pathlib import Path
import boto3
from botocore.exceptions import ClientError

name = "dh-search-lab"
dbid = name + "-pg"
region = os.getenv("AWS_REGION", "ap-southeast-2")
s = boto3.Session(region_name=region)
account = s.client("sts").get_caller_identity()["Account"]
print("Using", account, region, flush=True)
ec, db, iam, sm, logs, s3, ssm = [
    s.client(service)
    for service in ("ec2", "rds", "iam", "secretsmanager", "logs", "s3", "ssm")
]
bucket = f"{name}-{account}-{region}"
group = "/dh-academy/" + name
prefix = "/" + name + "/"
root = Path(__file__).resolve().parents[1]


def database():
    return db.describe_db_instances(DBInstanceIdentifier=dbid)["DBInstances"][0]


def instance():
    hits = [
        i
        for r in ec.describe_instances(
            Filters=[
                dict(Name="tag:Name", Values=[name]),
                dict(
                    Name="instance-state-name",
                    Values=["running", "stopped", "stopping", "pending"],
                ),
            ]
        )["Reservations"]
        for i in r["Instances"]
    ]
    if len(hits) != 1:
        raise RuntimeError("Expected one lab host")
    return hits[0]


def ensure(call, *codes, **kw):
    try:
        return call(**kw)
    except ClientError as e:
        if e.response["Error"]["Code"] not in codes:
            raise


def provision():
    vpc = ec.describe_vpcs(Filters=[dict(Name="is-default", Values=["true"])])["Vpcs"][
        0
    ]["VpcId"]
    subnets = sorted(
        x["SubnetId"]
        for x in ec.describe_subnets(
            Filters=[
                dict(Name="vpc-id", Values=[vpc]),
                dict(Name="default-for-az", Values=["true"]),
            ]
        )["Subnets"]
    )
    if len(subnets) < 2:
        raise RuntimeError("Two default subnets required")

    def security(suffix):
        n = name + "-" + suffix
        ensure(
            ec.create_security_group,
            "InvalidGroup.Duplicate",
            GroupName=n,
            Description="Private classroom",
            VpcId=vpc,
        )
        return ec.describe_security_groups(
            Filters=[
                dict(Name="group-name", Values=[n]),
                dict(Name="vpc-id", Values=[vpc]),
            ]
        )["SecurityGroups"][0]

    app = security("host")
    pg = security("db")
    tunnel_group = security("tunnel")["GroupId"]
    for rule in app["IpPermissions"]:
        if (
            rule["IpProtocol"] != "tcp"
            or rule["FromPort"] != 22
            or rule["ToPort"] != 22
            or rule["IpRanges"]
            or rule["Ipv6Ranges"]
            or rule["PrefixListIds"]
            or any(x["GroupId"] != tunnel_group for x in rule["UserIdGroupPairs"])
        ):
            raise RuntimeError("Unexpected host ingress")
    endpoints = [
        x
        for x in ec.describe_instance_connect_endpoints()["InstanceConnectEndpoints"]
        if x["VpcId"] == vpc
    ]
    if not endpoints:
        ec.create_instance_connect_endpoint(
            SubnetId=subnets[0], SecurityGroupIds=[tunnel_group], PreserveClientIp=False
        )
    elif not any(tunnel_group in x["SecurityGroupIds"] for x in endpoints):
        raise RuntimeError(
            "Existing unrelated EC2 Instance Connect endpoint in this VPC"
        )
    ensure(
        ec.authorize_security_group_ingress,
        "InvalidPermission.Duplicate",
        GroupId=app["GroupId"],
        IpPermissions=[
            dict(
                IpProtocol="tcp",
                FromPort=22,
                ToPort=22,
                UserIdGroupPairs=[dict(GroupId=tunnel_group)],
            )
        ],
    )
    ensure(
        ec.authorize_security_group_ingress,
        "InvalidPermission.Duplicate",
        GroupId=pg["GroupId"],
        IpPermissions=[
            dict(
                IpProtocol="tcp",
                FromPort=5432,
                ToPort=5432,
                UserIdGroupPairs=[dict(GroupId=app["GroupId"])],
            )
        ],
    )
    ensure(
        db.create_db_subnet_group,
        "DBSubnetGroupAlreadyExists",
        DBSubnetGroupName=name,
        DBSubnetGroupDescription="DH search lab",
        SubnetIds=subnets[:2],
    )
    ensure(
        db.create_db_instance,
        "DBInstanceAlreadyExists",
        DBInstanceIdentifier=dbid,
        DBInstanceClass="db.t4g.micro",
        Engine="postgres",
        EngineVersion=os.getenv("PG_VERSION", "16.13"),
        MasterUsername="labadmin",
        ManageMasterUserPassword=True,
        DBName="copilot",
        DBSubnetGroupName=name,
        VpcSecurityGroupIds=[pg["GroupId"]],
        AllocatedStorage=20,
        StorageType="gp3",
        StorageEncrypted=True,
        PubliclyAccessible=False,
        MultiAZ=False,
        BackupRetentionPeriod=0,
    )
    print("Database", database()["DBInstanceStatus"], flush=True)
    ensure(
        sm.create_secret,
        "ResourceExistsException",
        Name=prefix + "openrouter",
        Description="Empty for mock mode",
    )
    ensure(
        sm.create_secret,
        "ResourceExistsException",
        Name=prefix + "db-app",
        SecretString=secrets.token_urlsafe(36),
    )
    ensure(logs.create_log_group, "ResourceAlreadyExistsException", logGroupName=group)
    logs.put_retention_policy(logGroupName=group, retentionInDays=7)
    if bucket not in [b["Name"] for b in s3.list_buckets()["Buckets"]]:
        s3.create_bucket(
            Bucket=bucket, CreateBucketConfiguration=dict(LocationConstraint=region)
        )
    s3.put_public_access_block(
        Bucket=bucket,
        PublicAccessBlockConfiguration=dict(
            BlockPublicAcls=True,
            IgnorePublicAcls=True,
            BlockPublicPolicy=True,
            RestrictPublicBuckets=True,
        ),
    )
    trust = dict(
        Version="2012-10-17",
        Statement=[
            dict(
                Effect="Allow",
                Principal={"Service": "ec2.amazonaws.com"},
                Action="sts:AssumeRole",
            )
        ],
    )
    ensure(
        iam.create_role,
        "EntityAlreadyExists",
        RoleName=name,
        AssumeRolePolicyDocument=json.dumps(trust),
    )

    def allow(actions, res):
        return dict(Effect="Allow", Action=actions, Resource=res)

    rules = [
        allow(
            "secretsmanager:GetSecretValue",
            [
                sm.describe_secret(SecretId=prefix + k)["ARN"]
                for k in ("openrouter", "db-app")
            ],
        ),
        allow(
            ["logs:CreateLogStream", "logs:PutLogEvents"],
            f"arn:aws:logs:{region}:{account}:log-group:{group}:*",
        ),
        allow("s3:GetObject", f"arn:aws:s3:::{bucket}/release.tar.gz"),
    ]
    iam.put_role_policy(
        RoleName=name,
        PolicyName="SearchRuntime",
        PolicyDocument=json.dumps(dict(Version="2012-10-17", Statement=rules)),
    )
    ensure(iam.create_instance_profile, "EntityAlreadyExists", InstanceProfileName=name)
    if not iam.get_instance_profile(InstanceProfileName=name)["InstanceProfile"][
        "Roles"
    ]:
        iam.add_role_to_instance_profile(InstanceProfileName=name, RoleName=name)
        time.sleep(16)
    ami = ssm.get_parameter(
        Name="/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
    )["Parameter"]["Value"]
    if not ec.describe_instances(
        Filters=[
            dict(Name="tag:Name", Values=[name]),
            dict(
                Name="instance-state-name",
                Values=["pending", "running", "stopped", "stopping"],
            ),
        ]
    )["Reservations"]:
        ec.run_instances(
            ImageId=ami,
            InstanceType="t3.small",
            MinCount=1,
            MaxCount=1,
            CreditSpecification=dict(CpuCredits="standard"),
            IamInstanceProfile=dict(Name=name),
            MetadataOptions=dict(HttpTokens="required", HttpPutResponseHopLimit=1),
            NetworkInterfaces=[
                dict(
                    AssociatePublicIpAddress=True,
                    DeviceIndex=0,
                    Groups=[app["GroupId"]],
                    SubnetId=subnets[0],
                )
            ],
            BlockDeviceMappings=[
                dict(
                    DeviceName="/dev/xvda",
                    Ebs=dict(
                        VolumeSize=16,
                        VolumeType="gp3",
                        Encrypted=True,
                        DeleteOnTermination=True,
                    ),
                )
            ],
            TagSpecifications=[
                dict(ResourceType="instance", Tags=[dict(Key="Name", Value=name)])
            ],
            UserData="""#!/bin/bash
set -eu
fallocate -l 2G /swapfile
chmod 600 /swapfile
mkswap /swapfile
swapon /swapfile
echo '/swapfile swap swap defaults 0 0' >> /etc/fstab
dnf install -y python3.11 python3.11-pip
""",
        )
    print(instance()["InstanceId"])


def remote(script, timeout=1200, port=None):
    import re

    host = instance()
    iid = host["InstanceId"]
    console = ec.get_console_output(InstanceId=iid, Latest=True).get("Output") or ""
    pub = re.search(r"ssh-ed25519 AAAA[A-Za-z0-9+/=]+", console)
    pin = root / "runtime" / (iid + ".pub")
    pin.parent.mkdir(parents=True, exist_ok=True)
    if pub:
        if pin.exists() and pin.read_text() != pub.group():
            raise RuntimeError("Host key changed")
        pin.write_text(pub.group())
    if not pin.exists():
        raise RuntimeError("EC2 host key not available yet")
    with tempfile.TemporaryDirectory() as folder:
        key = Path(folder) / "session"
        known = Path(folder) / "hosts"
        known.write_text(iid + " " + pin.read_text() + "\n", encoding="ascii")
        subprocess.run(
            ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)], check=True
        )
        s.client("ec2-instance-connect").send_ssh_public_key(
            InstanceId=iid,
            InstanceOSUser="ec2-user",
            SSHPublicKey=key.with_suffix(".pub").read_text().strip(),
            AvailabilityZone=host["Placement"]["AvailabilityZone"],
        )
        args = [
            "ssh",
            "-i",
            str(key),
            "-o",
            "IdentitiesOnly=yes",
            "-o",
            "ExitOnForwardFailure=yes",
            "-o",
            "BatchMode=yes",
            "-o",
            "StrictHostKeyChecking=yes",
            "-o",
            f'UserKnownHostsFile="{known.as_posix()}"',
            "-o",
            "HostKeyAlgorithms=ssh-ed25519",
            "-o",
            "ProxyCommand=aws ec2-instance-connect open-tunnel --instance-id %h --remote-port 22 --region "
            + region,
        ]
        if port:
            subprocess.run(
                args
                + ["-N", "-L", f"127.0.0.1:{port}:127.0.0.1:8000", "ec2-user@" + iid],
                check=True,
            )
        else:
            subprocess.run(
                args + ["ec2-user@" + iid, "sudo bash -se"],
                input=(script + "\n").encode(),
                check=True,
                timeout=timeout,
            )


def upload(files, action):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "release.tar.gz"
        with tarfile.open(path, "w:gz") as tar:
            for f in files:
                tar.add(f, arcname=f.relative_to(root), recursive=False)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        s3.upload_file(str(path), bucket, "release.tar.gz")
        try:
            remote(f"""mkdir -p /opt/copilot
cd /opt/copilot
aws s3 cp s3://{bucket}/release.tar.gz release.tar.gz --region {region} --only-show-errors
echo '{digest}  release.tar.gz' | sha256sum -c -
tar xzf release.tar.gz
{action}""")
        finally:
            s3.delete_object(Bucket=bucket, Key="release.tar.gz")


def deps():
    upload(
        [root / "deploy/requirements.txt"],
        """cloud-init status --wait || true
python3.11 -m venv venv
venv/bin/python -m pip install -q --upgrade pip
venv/bin/python -m pip install --only-binary=:all: --no-cache-dir -q -r deploy/requirements.txt
  venv/bin/python -m pip check
  venv/bin/python -c 'from ragas import SingleTurnSample; from ragas.metrics import AnswerCorrectness, Faithfulness, LLMContextPrecisionWithReference, LLMContextRecall, ResponseRelevancy'""",
    )


def status():
    host = instance()
    data = database()
    endpoints = ec.describe_instance_connect_endpoints()["InstanceConnectEndpoints"]
    print(
        "RDS",
        data["DBInstanceStatus"],
        "auto-start",
        data.get("AutomaticRestartTime"),
        "EC2",
        host["State"]["Name"],
        "endpoints",
        [x["State"] for x in endpoints if x["VpcId"] == host["VpcId"]],
    )


def release(bootstrap=False):
    data = database()
    if data["DBInstanceStatus"] != "available":
        raise RuntimeError("Wait for RDS first")
    files = [
        root / f
        for f in [
            "data/corpus/documents.jsonl",
            "data/manifest.json",
            "data/evaluation/questions.jsonl",
            "deploy/bootstrap.py",
            "deploy/install.sh",
            "runtime/reranker/model.onnx",
            "runtime/reranker/tokenizer.json",
            "frontend/dist/index.html",
        ]
    ]
    for pattern in (
        "backend/copilot/*.py",
        "frontend/dist/assets/index-*.js",
        "frontend/dist/assets/index-*.css",
        "frontend/dist/assets/*.woff2",
    ):
        files.extend(root.glob(pattern))
    for f in files:
        if not f.is_file() or f.is_symlink():
            raise ValueError(f)
        if f.suffix == ".js" and any(
            x in f.read_bytes() for x in (b"sk-or-", b"http://127.0.0.1:8000")
        ):
            raise ValueError("Check production frontend environment")
    guard_file = root / "runtime" / "guardrail.json"
    guard_id = json.loads(guard_file.read_text())["id"] if guard_file.is_file() else ""
    if guard_id and not guard_id.isalnum():
        raise ValueError("Invalid guardrail ID")
    admin = data["MasterUserSecret"]["SecretArn"] if bootstrap else ""
    if bootstrap:
        statement = dict(
            Effect="Allow", Action="secretsmanager:GetSecretValue", Resource=admin
        )
        iam.put_role_policy(
            RoleName=name,
            PolicyName="InitPgvector",
            PolicyDocument=json.dumps(
                dict(Version="2012-10-17", Statement=[statement])
            ),
        )
    try:
        upload(
            files,
            f"""cat >/etc/copilot.conf <<'ENV'
AWS_REGION={region}
PGHOST={data["Endpoint"]["Address"]}
COPILOT_DB_SECRET={prefix}db-app
COPILOT_OPENROUTER_SECRET={prefix}openrouter
COPILOT_LOG_GROUP={group}
COPILOT_GUARDRAIL_ID={guard_id}
ENV
sed -i 's/\\r$//' deploy/install.sh
bash deploy/install.sh {admin}""",
        )
    finally:
        if bootstrap:
            iam.delete_role_policy(RoleName=name, PolicyName="InitPgvector")


def verify():
    remote("""cd /opt/copilot/backend
set -a
source /etc/copilot.conf
set +a
../venv/bin/python - <<'PY'
import json,urllib.request
from copilot.vectors import connect
base="http://127.0.0.1:8000"
with connect() as db:
    print(db.execute("SELECT current_user,vector_dims(embedding),count(*) FROM chunks GROUP BY 1,2").fetchall())
    print("TLS",db.execute("SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()").fetchone())
assert b'root' in urllib.request.urlopen(base).read()
w=json.load(urllib.request.urlopen(base+"/api/workspace"))
print(w["provider"],w["store"],w["chunk_count"])
assert w["provider"]=="mock"
for flag in (False,True):
    payload=dict(question="When did the spike in HTTP 429 responses start?",rerank=flag,top_k=1)
    req=urllib.request.Request(base+"/api/query",json.dumps(payload).encode(),{"Content-Type":"application/json"})
    r=json.load(urllib.request.urlopen(req))
    print(r["request_id"],r["timings_ms"],r["answer"][:145],r["candidates"].get("reranked",[{}])[0].get("before"))
    assert r["citations"]==r["selected"] and ("09:10" in r["answer"])==flag
PY""")


def diagnose():
    remote("""systemctl is-active copilot || true
journalctl -u copilot --no-pager -n 50 | grep -E 'Error:|Exception:|failed|ModuleNotFound|Started|Stopped|AccessDenied|InvalidRequest' | tail -10
free -h""")


def waitdb(target):
    for _ in range(120):
        state = database()["DBInstanceStatus"]
        if state == target:
            return
        if state in ("failed", "incompatible-parameters"):
            raise RuntimeError(state)
        time.sleep(15)
    raise TimeoutError(state)


def start():
    if database()["DBInstanceStatus"] == "stopping":
        waitdb("stopped")
    if database()["DBInstanceStatus"] == "stopped":
        db.start_db_instance(DBInstanceIdentifier=dbid)
    print("Waiting for PostgreSQL", flush=True)
    waitdb("available")
    host = instance()
    ids = [host["InstanceId"]]
    if host["State"]["Name"] == "stopping":
        ec.get_waiter("instance_stopped").wait(InstanceIds=ids)
    if instance()["State"]["Name"] == "stopped":
        ec.start_instances(InstanceIds=ids)
    print("Waiting for EC2", flush=True)
    ec.get_waiter("instance_running").wait(InstanceIds=ids)
    ec.get_waiter("instance_status_ok").wait(InstanceIds=ids)
    pending = root / "runtime" / f"{ids[0]}.logging-pending"
    if pending.is_file():
        print("Installing queued CloudWatch request logging update...", flush=True)
        release()
        remote(
            "curl -fsS --retry 30 --retry-connrefused --retry-delay 4 http://127.0.0.1:8000/api/workspace -o /dev/null"
        )
        pending.replace(pending.with_suffix(".logging-installed"))
    tunnel()


def tunnel():
    remote(
        "curl -fsS --retry 30 --retry-connrefused --retry-delay 4 http://127.0.0.1:8000/api/workspace -o /dev/null"
    )
    print(
        "Open http://search.dhacademy.localhost:8765 and keep this terminal open. Ctrl+C closes the tunnel only.",
        flush=True,
    )
    remote("", port=8765)


def stop():
    host = instance()
    ids = [host["InstanceId"]]
    if host["State"]["Name"] == "running":
        ec.stop_instances(InstanceIds=ids)
    print("Stopping EC2", flush=True)
    ec.get_waiter("instance_stopped").wait(InstanceIds=ids)
    if database()["DBInstanceStatus"] == "starting":
        waitdb("available")
    if database()["DBInstanceStatus"] == "available":
        db.stop_db_instance(DBInstanceIdentifier=dbid)
    print("Waiting for RDS to stop", flush=True)
    waitdb("stopped")
    print(
        "Both stopped. RDS auto-starts after seven days.",
        database().get("AutomaticRestartTime"),
    )


def set_key():
    from getpass import getpass

    if not sys.stdin.isatty():
        raise RuntimeError("Use an interactive terminal")
    key = getpass(
        "OpenRouter API key (hidden, or type MOCK to disable live mode): "
    ).strip()
    if key != "MOCK" and not key.startswith("sk-or-"):
        raise ValueError("Invalid OpenRouter key")
    sm.put_secret_value(
        SecretId=prefix + "openrouter",
        SecretString=json.dumps({"OPENROUTER_API_KEY": "" if key == "MOCK" else key}),
    )
    if instance()["State"]["Name"] == "running":
        remote("systemctl restart copilot")
    print("Secret updated. Live mode incurs OpenRouter usage when enabled.")


actions = {
    "start": start,
    "stop": stop,
    "key": set_key,
    "tunnel": tunnel,
    "provision": provision,
    "deps": deps,
    "status": status,
    "bootstrap": lambda: release(True),
    "release": release,
    "verify": verify,
    "diagnose": diagnose,
}
if __name__ == "__main__":
    try:
        actions[sys.argv[1]]()
    except KeyboardInterrupt:
        print("Interrupted. Run Stop-Lab.ps1 to stop compute.")
