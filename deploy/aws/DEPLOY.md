# AWS Deployment Guide

Architecture: **ECR (image registry) -> ECS Fargate (compute) -> RDS Postgres (database) -> ALB (load balancer)**.
This gives high availability (multiple Fargate tasks across AZs behind a load balancer) and
production-level scalability (ECS service auto-scaling on CPU/memory) without managing servers.

## 1. Build & push image to ECR

```bash
aws ecr create-repository --repository-name saas-backend --region <REGION>

aws ecr get-login-password --region <REGION> | \
  docker login --username AWS --password-stdin <ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com

docker build -t saas-backend .
docker tag saas-backend:latest <ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com/saas-backend:latest
docker push <ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com/saas-backend:latest
```

## 2. Provision RDS Postgres

```bash
aws rds create-db-instance \
  --db-instance-identifier saas-backend-db \
  --db-instance-class db.t4g.micro \
  --engine postgres \
  --engine-version 16 \
  --master-username saas_admin \
  --master-user-password <STRONG_PASSWORD> \
  --allocated-storage 20 \
  --vpc-security-group-ids <SG_ID> \
  --db-subnet-group-name <SUBNET_GROUP> \
  --no-publicly-accessible \
  --multi-az
```
`--multi-az` gives automatic failover -> the "high availability" part of the resume bullet.

## 3. Store secrets in AWS Secrets Manager

```bash
aws secretsmanager create-secret --name saas/database-url \
  --secret-string "postgresql+asyncpg://saas_admin:<PASSWORD>@<RDS_ENDPOINT>:5432/saas_db"

aws secretsmanager create-secret --name saas/jwt-secret \
  --secret-string "$(openssl rand -hex 32)"
```

## 4. Register ECS task definition + create service

```bash
aws ecs register-task-definition --cli-input-json file://deploy/aws/ecs-task-definition.json

aws ecs create-service \
  --cluster saas-cluster \
  --service-name saas-backend-svc \
  --task-definition saas-backend \
  --desired-count 3 \
  --launch-type FARGATE \
  --network-configuration "awsvpcConfiguration={subnets=[<SUBNET_IDS>],securityGroups=[<SG_ID>],assignPublicIp=ENABLED}" \
  --load-balancers "targetGroupArn=<TG_ARN>,containerName=saas-backend-api,containerPort=8000"
```
`--desired-count 3` -> 3 replicas spread across AZs behind the ALB = high availability.

## 5. Attach Application Load Balancer + target group health check

- Target group health check path: `/health`
- ALB listener: HTTPS:443 -> forward to target group (attach ACM cert for TLS)

## 6. Auto-scaling (optional but recommended for the "scalable" claim)

```bash
aws application-autoscaling register-scalable-target \
  --service-namespace ecs \
  --resource-id service/saas-cluster/saas-backend-svc \
  --scalable-dimension ecs:service:DesiredCount \
  --min-capacity 2 --max-capacity 10

aws application-autoscaling put-scaling-policy \
  --policy-name cpu-target-tracking \
  --service-namespace ecs \
  --resource-id service/saas-cluster/saas-backend-svc \
  --scalable-dimension ecs:service:DesiredCount \
  --policy-type TargetTrackingScaling \
  --target-tracking-scaling-policy-configuration \
    '{"TargetValue": 60, "PredefinedMetricSpecification": {"PredefinedMetricType": "ECSServiceAverageCPUUtilization"}}'
```

## 7. Run migrations against RDS

Run as a one-off ECS task (recommended over baking into every container boot):
```bash
aws ecs run-task --cluster saas-cluster --task-definition saas-backend \
  --overrides '{"containerOverrides":[{"name":"saas-backend-api","command":["alembic","upgrade","head"]}]}' \
  --launch-type FARGATE --network-configuration "awsvpcConfiguration={subnets=[<SUBNET_IDS>],securityGroups=[<SG_ID>]}"
```

## Cheaper alternative for a portfolio demo

If you just want something live to link on your resume without RDS/ECS cost:
- **Render.com** or **Railway.app**: connect the GitHub repo, they auto-detect the Dockerfile, add a managed
  Postgres addon, set env vars, done in ~10 minutes. Good enough to demo "Docker + cloud deployment" in an interview
  without an AWS bill. Mention in interviews that the same Dockerfile is AWS-ECS-ready (this repo includes the
  full ECS task definition + Secrets Manager + ALB setup above) and walk through this doc if asked "how would
  you actually deploy this to AWS".
