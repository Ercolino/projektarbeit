output "shop_api_url" {
  value = "https://${azurerm_container_app.shop_api.ingress[0].fqdn}"
}

output "keycloak_url" {
  value = "https://${local.kc_fqdn}/auth"
}

output "oidc_issuer" {
  value = local.issuer
}

output "acr_login_server" {
  value = azurerm_container_registry.acr.login_server
}

output "key_vault_name" {
  value = azurerm_key_vault.kv.name
}

output "resource_group" {
  value = azurerm_resource_group.rg.name
}

