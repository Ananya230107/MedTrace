# AWS Build Summary

- Backend: FastAPI with Mangum for Lambda
- API: API Gateway
- Records: DynamoDB pay-per-request table
- Regulatory datasets: private S3 bucket
- Frontend: deployable as static Vite assets
- Region: ap-south-1
- Infrastructure: `infrastructure/template.yaml`

The template is reproducible but public deployment has not been confirmed until AWS authentication and a deployed health check complete.
