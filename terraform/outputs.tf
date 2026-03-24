output "api_url" {
  value = "${aws_api_gateway_stage.dev.invoke_url}/sobreviventes"
}
output "api_key_value" {
  description = "Valor da API Key para chamadas REST"
  value       = aws_api_gateway_api_key.titanic_key.value
  sensitive   = true
}
output "lambda_function_name" {
  value = aws_lambda_function.api.function_name
}
output "dynamodb_table_name" {
  value = aws_dynamodb_table.passengers.name
}
output "model_bucket_name" {
  value = aws_s3_bucket.model_bucket.id
}