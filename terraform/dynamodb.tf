resource "aws_dynamodb_table" "passengers" {
  name         = "${var.project_name}-passengers-${var.environment}"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "id"

  attribute {
    name = "id"
    type = "S"
  }

  tags = local.common_tags
}