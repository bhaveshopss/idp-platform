# Deployment & Usage Guide

This guide details how to run, use, and deploy the AI DevOps Platform.

## 1. Local Development (Usage)

To run the AI Agent locally:

1. **Prerequisites:**
    * Python 3.11+
    * Docker (optional, for container testing)
    * Google Gemini API Key

2. **Environment Setup:**
    Create a `.env` file in `idp-platform/` (see `.env.example`):

    ```bash
    GOOGLE_API_KEY=your_key_here
    GEMINI_MODEL=gemini-2.0-flash
    ```

3. **Start the AI Agent:**

    ```bash
    cd idp-platform/ai-agent
    python3 -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt
    python main.py
    ```

    Server starts at `http://localhost:8000`.

4. **Verify & Use:**
    * **Health Check:** `curl http://localhost:8000/health`
    * **Diagnose Error:**

        ```bash
        curl -X POST http://localhost:8000/diagnose \
          -H "Content-Type: application/json" \
          -d '{
            "error_message": "Pod crashloopbackoff",
            "namespace": "production",
            "pod_name": "api-server"
          }'
        ```

## 2. Docker Deployment (Building the Artifacts)

To "ship" the application as a container image:

1. **Build the Image:**

    ```bash
    cd idp-platform/ai-agent
    docker build -t ai-devops-assistant:v1 .
    ```

2. **Run Container Locally:**

    ```bash
    docker run -p 8000:8000 --env-file ../.env ai-devops-assistant:v1
    ```

3. **Push to Registry (ECR/DockerHub):**

    ```bash
    # Example for ECR
    aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin <acc-id>.dkr.ecr.us-east-1.amazonaws.com
    docker tag ai-devops-assistant:v1 <acc-id>.dkr.ecr.us-east-1.amazonaws.com/ai-devops-assistant:v1
    docker push <acc-id>.dkr.ecr.us-east-1.amazonaws.com/ai-devops-assistant:v1
    ```

## 3. Infrastructure Provisioning (Terraform)

To provision the underlying AWS infrastructure:

1. **Initialize Terraform:**

    ```bash
    cd idp-platform/infra
    terraform init
    ```

2. **Plan & Apply:**

    ```bash
    terraform plan -out=tfplan
    terraform apply tfplan
    ```

    This creates the VPC, EKS Cluster, and RDS Database.

3. **Configure kubectl:**

    ```bash
    aws eks update-kubeconfig --region us-east-1 --name devops-platform-dev
    ```

## 4. GitOps Deployment (ArgoCD)

To deploy the application manifests to Kubernetes:

1. **Install ArgoCD (if not present):**

    ```bash
    kubectl create namespace argocd
    kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
    ```

2. **Apply Application Manifest:**

    ```bash
    kubectl apply -f idp-platform/gitops/argocd/application.yaml
    ```

    ArgoCD will automatically sync the manifests in `idp-platform/gitops/base/` to your cluster.

## 5. CI/CD Pipeline (GitHub Actions)

The `.github/workflows/ci.yml` pipeline handles automation:

* **On Pull Request:** Runs tests, linting, and Terraform validation.
* **On Push to Main:** Builds Docker image, pushes to ECR, and scans for vulnerabilities (Trivy).

To enable this, set GitHub Secrets:

* `AWS_ACCESS_KEY_ID`
* `AWS_SECRET_ACCESS_KEY`
* `GOOGLE_API_KEY` (for integration tests)
