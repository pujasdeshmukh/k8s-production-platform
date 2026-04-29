output "repository_urls" {
  description = "ECR repository URLs — use in deployment yamls"
  value = {
    for name, repo in aws_ecr_repository.repos :
    name => repo.repository_url
  }
}

output "registry_id" {
  description = "ECR registry ID"
  value       = values(aws_ecr_repository.repos)[0].registry_id
}
