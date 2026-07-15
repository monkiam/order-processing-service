# Order Processing Service

Serverless microservice for processing customer orders. Built with AWS Lambda, API Gateway, and DynamoDB.

## Architecture

```
Client → API Gateway → Lambda → DynamoDB
                         ↓
                    CloudWatch (logs, metrics, alarms)
```

## API

### POST /orders
Create a new order.

**Request:**
```json
{
  "product": "widget-pro",
  "quantity": 3,
  "email": "customer@example.com"
}
```

**Response (201):**
```json
{
  "orderId": "uuid",
  "status": "pending",
  "createdAt": "2026-07-14T12:00:00Z"
}
```

## Development

```bash
# Install dependencies
pip install -r requirements.txt -r requirements-dev.txt

# Run tests
pytest tests/ -v

# Lint
flake8 src/ --max-line-length=120

# Security scan
bandit -r src/
```

## Deployment

Deployments are automated via GitHub Actions on merge to `main`. The pipeline:
1. Runs linting and tests
2. Runs security scanning (bandit)
3. Deploys via SAM to us-east-1

## Infrastructure

Infrastructure is defined in `infra/template.yaml` (SAM/CloudFormation). Resources:
- Lambda function with X-Ray tracing
- API Gateway with access logging
- DynamoDB table with point-in-time recovery
- CloudWatch alarms for errors and duration
