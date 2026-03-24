# Mantemos o S3 apenas para guardar o seu modelo (.pkl)
resource "aws_s3_bucket" "model_bucket" {
  bucket = "${var.project_name}-model-${local.account_id}-${var.environment}"
  tags   = local.common_tags
}

resource "aws_s3_bucket_public_access_block" "model_bucket" {
  bucket                  = aws_s3_bucket.model_bucket.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_object" "model" {
  bucket = aws_s3_bucket.model_bucket.id
  key    = "modelo/model.pkl"
  source = "${path.module}/../modelo/model.pkl"
  etag   = filemd5("${path.module}/../modelo/model.pkl")
}

# Cria o Repositório de Imagens Docker na AWS (ECR)
resource "aws_ecr_repository" "lambda_repo" {
  name                 = "${var.project_name}-repo-${var.environment}"
  image_tag_mutability = "MUTABLE"
}

# Automação MLOps: Constrói e envia a imagem Docker localmente via PowerShell
resource "null_resource" "docker_build_push" {
  triggers = {
    handler_md5      = filemd5("${path.module}/../lambda/handler.py")
    requirements_md5 = filemd5("${path.module}/../lambda/requirements.txt")
    dockerfile_md5   = filemd5("${path.module}/../lambda/Dockerfile")
  }

  provisioner "local-exec" {
    interpreter = ["PowerShell", "-Command"]
    command     = <<-EOT
      $TOKEN = aws ecr get-login-password --region ${var.aws_region}
      docker login --username AWS --password $TOKEN ${aws_ecr_repository.lambda_repo.repository_url}
      docker build --platform linux/amd64 --provenance=false -t "${aws_ecr_repository.lambda_repo.repository_url}:latest" ../lambda/
      docker push "${aws_ecr_repository.lambda_repo.repository_url}:latest"
    EOT
  }
}

# Digest garante que a Lambda atualiza quando a imagem :latest mudar no ECR (tag sozinha não força update)
data "aws_ecr_image" "lambda" {
  depends_on      = [null_resource.docker_build_push]
  repository_name = aws_ecr_repository.lambda_repo.name
  image_tag       = "latest"
}

# A função Lambda usa a imagem Docker (URI com digest)
resource "aws_lambda_function" "api" {
  function_name = "${var.project_name}-handler-${var.environment}"
  role          = aws_iam_role.lambda_role.arn

  package_type = "Image"
  image_uri    = "${aws_ecr_repository.lambda_repo.repository_url}@${data.aws_ecr_image.lambda.image_digest}"

  timeout     = 29
  memory_size = 1024

  environment {
    variables = {
      DYNAMODB_TABLE = aws_dynamodb_table.passengers.name
      MODEL_BUCKET   = aws_s3_bucket.model_bucket.id
      MODEL_KEY      = "modelo/model.pkl"
    }
  }

  depends_on = [null_resource.docker_build_push, data.aws_ecr_image.lambda]
  tags       = local.common_tags
}

# Permissão para o API Gateway chamar a Lambda
resource "aws_lambda_permission" "api_gateway" {
  statement_id  = "AllowAPIGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.api.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_api_gateway_rest_api.titanic.execution_arn}/*/*"
}