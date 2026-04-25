# K8s Production Platform

A production-grade Kubernetes platform for a microservices-based OTT streaming
backend, deployed on AWS EKS. Built with DevOps and SRE best practices including
zero-downtime deployments, autoscaling, secrets management, RBAC, and full
observability.

---

## Architecture
┌─────────────────┐
                    │   GitHub Actions  │
                    │   CI/CD Pipeline  │
                    └────────┬─────────┘
                             │ push to main
                             ▼
                ┌────────────────────────┐
                │     AWS ECR Registry    │
                │  auth | content | nginx │
                └────────────────────────┘
                             │
                             ▼
┌────────────────────────────────────────────────────────┐
│                    AWS EKS Cluster                      │
│                  namespace: production                  │
│                                                        │
│  ┌─────────────┐   ┌─────────────┐   ┌─────────────┐  │
│  │ auth-service│   │  content-   │   │ api-gateway │  │
│  │  (Flask)    │   │  service    │   │   (nginx)   │  │
│  │  HPA 2-10  │   │  (Flask)    │   │  HPA 2-10  │  │
│  │  PDB min:1 │   │  HPA 2-10  │   │  PDB min:1 │  │
│  └─────────────┘   │  PDB min:1 │   └──────┬──────┘  │
│                    └─────────────┘          │          │
│                                             │ LoadBalancer
│  ┌──────────────────────────────────────┐   │          │
│  │         AWS Secrets Manager          │   │          │
│  │  production/auth-service → JWT_SECRET│   │          │
│  └──────────────────────────────────────┘   │          │
│                                             │          │
│  ┌──────────────────────────────────────┐   │          │
│  │      Prometheus + Grafana            │   │          │
│  │   SLO dashboards + alerting          │   │          │
│  └──────────────────────────────────────┘   │          │
└────────────────────────────────────────────────────────┘
│
▼
Internet Traffic
---

## Services

| Service | Language | Port | Purpose |
|---------|----------|------|---------|
| auth-service | Python/Flask | 5000 | JWT authentication — /login, /verify, /health |
| content-service | Python/Flask | 5001 | Content catalogue — /content, /content/:id, /health |
| api-gateway | Nginx | 80 | Reverse proxy — routes /auth/* and /content/* |

---

## Key Features

### Zero-Downtime Deployments
All deployments use RollingUpdate strategy with maxSurge: 1 and
maxUnavailable: 0. New pods must pass readiness probes before old
pods are terminated. Automated rollback triggers if deployment fails.

### Autoscaling
HPA configured on auth-service and content-service scaling between
2 and 10 replicas based on CPU (60%) and memory (70%) thresholds.
Scale-up stabilization: 30s. Scale-down stabilization: 300s.

### Secrets Management
JWT secrets stored in AWS Secrets Manager. External Secrets Operator
syncs secrets into K8s automatically every hour. Pods never have
direct AWS credentials — access controlled via IRSA.

### RBAC — Least Privilege
Each service has its own ServiceAccount with minimal permissions.
auth-service can only read its own secret. content-service can only
read configmaps and pods. api-gateway can only read services.

### PodDisruptionBudgets
All deployments have PDBs ensuring minimum 1 pod stays running
during node drains, upgrades, and voluntary disruptions.

### Observability
Prometheus scrapes all services. Grafana dashboards show pod status,
CPU/memory usage, HPA replica counts, and pod restarts. Alertmanager
routes P1 alerts to Slack immediately, P2 within 30 minutes.

---

## Project Structure
k8s-production-platform/
├── app/
│   ├── auth-service/          # JWT auth microservice
│   ├── content-service/       # Content catalogue microservice
│   └── api-gateway/           # Nginx reverse proxy
├── k8s/
│   ├── namespaces/            # Namespace definitions
│   ├── auth-service/          # Deployment, Service, HPA, PDB
│   ├── content-service/       # Deployment, Service, HPA, PDB
│   ├── api-gateway/           # Deployment, Service, PDB
│   ├── rbac/                  # ServiceAccounts, Roles, RoleBindings
│   └── secrets/               # External Secrets Operator config
├── .github/
│   └── workflows/
│       └── deploy.yaml        # CI/CD pipeline
├── monitoring/
│   ├── prometheus-values.yaml # kube-prometheus-stack Helm values
│   └── grafana-dashboard.json # Production dashboard
└── docs/
├── architecture.md        # Detailed architecture decisions
└── runbook.md             # Incident response procedures
---

## Prerequisites

- AWS CLI configured
- kubectl installed
- Helm 3.x installed
- eksctl installed

---

## Setup & Deployment

### 1. Create EKS Cluster
```bash
eksctl create cluster \
  --name k8s-production-platform \
  --region ap-south-1 \
  --nodegroup-name production-nodes \
  --node-type t3.medium \
  --nodes 2 \
  --nodes-min 2 \
  --nodes-max 5 \
  --managed
```

### 2. Configure ECR Repositories
```bash
aws ecr create-repository --repository-name auth-service --region ap-south-1
aws ecr create-repository --repository-name content-service --region ap-south-1
aws ecr create-repository --repository-name api-gateway --region ap-south-1
```

### 3. Install External Secrets Operator
```bash
helm repo add external-secrets https://charts.external-secrets.io
helm install external-secrets external-secrets/external-secrets \
  -n external-secrets \
  --create-namespace
```

### 4. Install Monitoring Stack
```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm install monitoring prometheus-community/kube-prometheus-stack \
  -n monitoring \
  --create-namespace \
  -f monitoring/prometheus-values.yaml
```

### 5. Deploy Application
```bash
# Apply all manifests
kubectl apply -f k8s/namespaces/
kubectl apply -f k8s/rbac/
kubectl apply -f k8s/secrets/
kubectl apply -f k8s/auth-service/
kubectl apply -f k8s/content-service/
kubectl apply -f k8s/api-gateway/

# Verify
kubectl get all -n production
```

### 6. Add GitHub Secrets
Add these secrets to your GitHub repository settings:
AWS_ACCOUNT_ID
AWS_ACCESS_KEY_ID
AWS_SECRET_ACCESS_KEY
---

## CI/CD Pipeline
Code Push → GitHub Actions
│
├── Job 1: Test
│     └── pytest on all services
│
├── Job 2: Build & Push
│     ├── Docker build each service
│     ├── Tag with git SHA (e.g. a1b2c3d)
│     └── Push to AWS ECR
│
└── Job 3: Deploy
├── kubectl set image (rolling update)
├── kubectl rollout status (health check)
├── Apply HPA and PDB
└── Auto rollback on failure

---

## API Endpoints

### Auth Service
POST /auth/login     — Get JWT token
POST /auth/verify    — Verify JWT token
GET  /auth/health    — Liveness probe
GET  /auth/ready     — Readiness probe
### Content Service
GET /content/              — Full catalogue
GET /content/?type=sports  — Filter by type
GET /content/:id           — Single item
GET /content/health        — Liveness probe
GET /content/ready         — Readiness probe
---

## Monitoring & Alerts

| Alert | Condition | Severity |
|-------|-----------|----------|
| PodCrashLooping | Restart rate > 0 for 5m | Critical |
| HighCPUUsage | CPU > 80% for 5m | Warning |
| HighMemoryUsage | Memory > 85% of limit for 5m | Warning |
| HPAAtMaxReplicas | HPA at max for 10m | Warning |
| ServiceNoReadyPods | 0 ready pods for 1m | Critical |

---

## Tech Stack

| Category | Technology |
|----------|------------|
| Container Orchestration | Kubernetes (AWS EKS) |
| CI/CD | GitHub Actions |
| Container Registry | AWS ECR |
| Secret Management | AWS Secrets Manager + External Secrets Operator |
| Infrastructure | AWS (EKS, ECR, Secrets Manager, NLB) |
| Monitoring | Prometheus + Grafana |
| Alerting | Alertmanager + Slack |
| Languages | Python (Flask), Nginx |

---

## Author

Puja Deshmukh — DevOps & SRE Engineer
[GitHub](https://github.com/pujasd2002) |
[LinkedIn](https://linkedin.com/in/puja-deshmukh)
