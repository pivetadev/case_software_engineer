resource "aws_api_gateway_rest_api" "titanic" {
  name        = "${var.project_name}-${var.environment}"
  description = "API de predição de sobrevivência no Titanic"
  tags        = local.common_tags
}

resource "aws_api_gateway_deployment" "titanic" {
  rest_api_id = aws_api_gateway_rest_api.titanic.id

  triggers = {
    redeployment = sha1(jsonencode({
      root_integration  = aws_api_gateway_integration.root_any.id
      proxy_integration = aws_api_gateway_integration.proxy_any.id
      root_method       = aws_api_gateway_method.root_any.id
      proxy_method      = aws_api_gateway_method.proxy_any.id
    }))
  }

  lifecycle {
    create_before_destroy = true
  }

  depends_on = [
    aws_api_gateway_integration.root_any,
    aws_api_gateway_integration.proxy_any,
  ]
}

resource "aws_api_gateway_stage" "dev" {
  deployment_id = aws_api_gateway_deployment.titanic.id
  rest_api_id   = aws_api_gateway_rest_api.titanic.id
  stage_name    = var.environment
  tags          = local.common_tags
}

resource "aws_api_gateway_resource" "proxy" {
  rest_api_id = aws_api_gateway_rest_api.titanic.id
  parent_id   = aws_api_gateway_rest_api.titanic.root_resource_id
  path_part   = "{proxy+}"
}

resource "aws_api_gateway_method" "proxy_any" {
  rest_api_id      = aws_api_gateway_rest_api.titanic.id
  resource_id      = aws_api_gateway_resource.proxy.id
  http_method      = "ANY"
  authorization    = "NONE"
  api_key_required = true
}

resource "aws_api_gateway_integration" "proxy_any" {
  rest_api_id             = aws_api_gateway_rest_api.titanic.id
  resource_id             = aws_api_gateway_resource.proxy.id
  http_method             = aws_api_gateway_method.proxy_any.http_method
  integration_http_method = "POST"
  type                    = "AWS_PROXY"
  uri                     = aws_lambda_function.api.invoke_arn
}

resource "aws_api_gateway_method" "root_any" {
  rest_api_id      = aws_api_gateway_rest_api.titanic.id
  resource_id      = aws_api_gateway_rest_api.titanic.root_resource_id
  http_method      = "ANY"
  authorization    = "NONE"
  api_key_required = true
}

resource "aws_api_gateway_integration" "root_any" {
  rest_api_id             = aws_api_gateway_rest_api.titanic.id
  resource_id             = aws_api_gateway_rest_api.titanic.root_resource_id
  http_method             = aws_api_gateway_method.root_any.http_method
  integration_http_method = "POST"
  type                    = "AWS_PROXY"
  uri                     = aws_lambda_function.api.invoke_arn
}

resource "aws_api_gateway_api_key" "titanic_key" {
  name    = "${var.project_name}-key-${var.environment}"
  enabled = true
}

resource "aws_api_gateway_usage_plan" "titanic_plan" {
  name = "${var.project_name}-plan-${var.environment}"

  api_stages {
    api_id = aws_api_gateway_rest_api.titanic.id
    stage  = aws_api_gateway_stage.dev.stage_name
  }
}

resource "aws_api_gateway_usage_plan_key" "titanic_usage_key" {
  key_id        = aws_api_gateway_api_key.titanic_key.id
  key_type      = "API_KEY"
  usage_plan_id = aws_api_gateway_usage_plan.titanic_plan.id
}