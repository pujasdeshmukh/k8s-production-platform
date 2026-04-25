# Production Runbook — K8s Production Platform

## Overview
This runbook covers common incident scenarios for the k8s-production-platform
running on AWS EKS. Follow these procedures during production incidents.

---

## Incident Severity Levels

| Level | Description | Response Time | Example |
|-------|-------------|---------------|---------|
| P1 | Full service outage | Immediate | All pods down, no traffic served |
| P2 | Partial degradation | 30 minutes | One service down, others healthy |
| P3 | Performance issue | 2 hours | High latency, not an outage |

---

## Scenario 1 — Pod CrashLoopBackOff

### Symptoms
- Grafana alert: PodCrashLooping fired
- kubectl get pods shows CrashLoopBackOff
- Users reporting errors

### Diagnosis Steps
```bash
# 1. Identify the crashing pod
kubectl get pods -n production

# 2. Check current logs
kubectl logs <pod-name> -n production

# 3. Check previous container logs (before crash)
kubectl logs <pod-name> -n production --previous

# 4. Check events
kubectl describe pod <pod-name> -n production

# 5. Check exit code
# Exit 137 = OOMKilled (increase memory limit)
# Exit 1   = Application error (check logs)
# Exit 2   = Misuse of shell command
```

### Resolution
```bash
# If OOMKilled — patch memory limit
kubectl patch deployment <name> -n production \
  -p '{"spec":{"template":{"spec":{"containers":[{"name":"<name>","resources":{"limits":{"memory":"256Mi"}}}]}}}}'

# If application error — rollback
kubectl rollout undo deployment/<name> -n production
kubectl rollout status deployment/<name> -n production
```

---

## Scenario 2 — High Memory / CPU Usage

### Symptoms
- Grafana alert: HighMemoryUsage or HighCPUUsage
- HPA scaling pods aggressively
- Possible OOMKills starting

### Diagnosis Steps
```bash
# Check resource usage
kubectl top pods -n production
kubectl top nodes

# Check HPA status
kubectl get hpa -n production

# Check if HPA is at max replicas
kubectl describe hpa -n production
```

### Resolution
```bash
# Short term — manually scale up
kubectl scale deployment/<name> --replicas=5 -n production

# Check if it is a traffic spike
kubectl logs <pod-name> -n production | tail -100

# If HPA at max and still overloaded — increase maxReplicas
kubectl patch hpa <name>-hpa -n production \
  -p '{"spec":{"maxReplicas":15}}'
```

---

## Scenario 3 — Failed Deployment

### Symptoms
- GitHub Actions deploy job failed
- New pods stuck in ImagePullBackOff or CrashLoopBackOff
- Rollback triggered automatically

### Diagnosis Steps
```bash
# Check rollout status
kubectl rollout status deployment/<name> -n production

# Check rollout history
kubectl rollout history deployment/<name> -n production

# Check pod events
kubectl describe pod <pod-name> -n production
```

### Resolution
```bash
# Rollback to previous version
kubectl rollout undo deployment/<name> -n production

# Rollback to specific revision
kubectl rollout undo deployment/<name> -n production --to-revision=2

# Verify rollback
kubectl rollout status deployment/<name> -n production
kubectl get pods -n production
```

---

## Scenario 4 — Node Not Ready

### Symptoms
- kubectl get nodes shows NotReady
- Pods being evicted and rescheduled
- Possible Pending pods if no capacity

### Diagnosis Steps
```bash
# Check node status
kubectl get nodes
kubectl describe node <node-name>

# Check system pods on that node
kubectl get pods -n kube-system -o wide | grep <node-name>

# Check node resource pressure
kubectl describe node <node-name> | grep -A5 Conditions
```

### Resolution
```bash
# Cordon node immediately — stop new pods landing
kubectl cordon <node-name>

# If node recovers — uncordon
kubectl uncordon <node-name>

# If node is dead — drain and terminate
kubectl drain <node-name> \
  --ignore-daemonsets \
  --force \
  --delete-emptydir-data

# Scale up ASG in AWS console to replace the node
```

---

## Scenario 5 — HPA Not Scaling

### Symptoms
- CPU/memory high but pod count not increasing
- kubectl get hpa shows unknown metrics

### Diagnosis Steps
```bash
# Check metrics-server is running
kubectl get pods -n kube-system | grep metrics-server

# Check HPA description
kubectl describe hpa <name>-hpa -n production

# Check metrics availability
kubectl top pods -n production
```

### Resolution
```bash
# If metrics-server down — restart it
kubectl rollout restart deployment/metrics-server -n kube-system

# If ASG at max capacity — increase max size in AWS console
# Then update HPA maxReplicas
kubectl patch hpa <name>-hpa -n production \
  -p '{"spec":{"maxReplicas":20}}'
```

---

## Useful Commands Quick Reference

```bash
# Full production namespace overview
kubectl get all -n production

# Watch pods live
kubectl get pods -n production -w

# Check all events in namespace
kubectl get events -n production --sort-by='.lastTimestamp'

# Port forward for local debugging
kubectl port-forward svc/auth-service 5000:5000 -n production

# Check secret exists
kubectl get secret auth-secrets -n production

# Force pod restart
kubectl rollout restart deployment/<name> -n production
```
