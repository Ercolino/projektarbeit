data "azurerm_client_config" "current" {}

resource "random_string" "suffix" {
  length  = 5
  upper   = false
  special = false
}

locals {
  name        = "${var.prefix}-${random_string.suffix.result}"
  alnum       = replace(local.name, "-", "")
  tags        = merge(var.tags, { project = "review-shop", managed_by = "terraform", data_class = "personal-pseudonymized" })
  apps_domain = azurerm_container_app_environment.env.default_domain
  kc_fqdn     = "keycloak.${local.apps_domain}"
  issuer      = "https://${local.kc_fqdn}/auth/realms/shop"
}

resource "azurerm_resource_group" "rg" {
  name     = "rg-${local.name}"
  location = var.location
  tags     = local.tags
}

# =============================================================== Monitoring
resource "azurerm_log_analytics_workspace" "law" {
  name                = "law-${local.name}"
  location            = azurerm_resource_group.rg.location
  resource_group_name = azurerm_resource_group.rg.name
  sku                 = "PerGB2018"
  retention_in_days   = var.log_retention_days
  tags                = local.tags
}

# ================================================================== Netzwerk
resource "azurerm_virtual_network" "vnet" {
  name                = "vnet-${local.name}"
  location            = azurerm_resource_group.rg.location
  resource_group_name = azurerm_resource_group.rg.name
  address_space       = ["10.20.0.0/16"]
  tags                = local.tags
}

resource "azurerm_subnet" "apps" {
  name                 = "snet-apps"
  resource_group_name  = azurerm_resource_group.rg.name
  virtual_network_name = azurerm_virtual_network.vnet.name
  address_prefixes     = ["10.20.0.0/23"]

  delegation {
    name = "containerapps"
    service_delegation {
      name    = "Microsoft.App/environments"
      actions = ["Microsoft.Network/virtualNetworks/subnets/join/action"]
    }
  }
}

resource "azurerm_subnet" "db" {
  name                 = "snet-db"
  resource_group_name  = azurerm_resource_group.rg.name
  virtual_network_name = azurerm_virtual_network.vnet.name
  address_prefixes     = ["10.20.2.0/24"]

  delegation {
    name = "postgres"
    service_delegation {
      name    = "Microsoft.DBforPostgreSQL/flexibleServers"
      actions = ["Microsoft.Network/virtualNetworks/subnets/join/action"]
    }
  }
}

resource "azurerm_subnet" "pe" {
  name                              = "snet-private-endpoints"
  resource_group_name               = azurerm_resource_group.rg.name
  virtual_network_name              = azurerm_virtual_network.vnet.name
  address_prefixes                  = ["10.20.3.0/24"]
  private_endpoint_network_policies = "Enabled"
}

# Datenbank-Subnetz: nur PostgreSQL aus dem App-Subnetz erlaubt
resource "azurerm_network_security_group" "db" {
  name                = "nsg-db-${local.name}"
  location            = azurerm_resource_group.rg.location
  resource_group_name = azurerm_resource_group.rg.name
  tags                = local.tags

  security_rule {
    name                       = "allow-postgres-from-apps"
    priority                   = 100
    direction                  = "Inbound"
    access                     = "Allow"
    protocol                   = "Tcp"
    source_port_range          = "*"
    destination_port_range     = "5432"
    source_address_prefix      = "10.20.0.0/23"
    destination_address_prefix = "10.20.2.0/24"
  }

  security_rule {
    name                       = "deny-all-other-vnet-inbound"
    priority                   = 4000
    direction                  = "Inbound"
    access                     = "Deny"
    protocol                   = "*"
    source_port_range          = "*"
    destination_port_range     = "*"
    source_address_prefix      = "VirtualNetwork"
    destination_address_prefix = "*"
  }
}

resource "azurerm_subnet_network_security_group_association" "db" {
  subnet_id                 = azurerm_subnet.db.id
  network_security_group_id = azurerm_network_security_group.db.id
}

resource "azurerm_private_dns_zone" "postgres" {
  name                = "${local.name}.private.postgres.database.azure.com"
  resource_group_name = azurerm_resource_group.rg.name
  tags                = local.tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "postgres" {
  name                  = "link-postgres"
  resource_group_name   = azurerm_resource_group.rg.name
  private_dns_zone_name = azurerm_private_dns_zone.postgres.name
  virtual_network_id    = azurerm_virtual_network.vnet.id
}

resource "azurerm_private_dns_zone" "kv" {
  name                = "privatelink.vaultcore.azure.net"
  resource_group_name = azurerm_resource_group.rg.name
  tags                = local.tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "kv" {
  name                  = "link-kv"
  resource_group_name   = azurerm_resource_group.rg.name
  private_dns_zone_name = azurerm_private_dns_zone.kv.name
  virtual_network_id    = azurerm_virtual_network.vnet.id
}

# ================================================================= Secrets
resource "random_password" "pg_admin" {
  length           = 32
  special          = true
  override_special = "-_"
}

resource "random_password" "pseudonym_key" {
  length  = 48
  special = false
}

resource "random_password" "sentiment_token" {
  length  = 48
  special = false
}

resource "random_password" "kc_admin" {
  length           = 24
  special          = true
  override_special = "-_!"
}

resource "azurerm_key_vault" "kv" {
  name                          = substr("kv${local.alnum}", 0, 24)
  location                      = azurerm_resource_group.rg.location
  resource_group_name           = azurerm_resource_group.rg.name
  tenant_id                     = data.azurerm_client_config.current.tenant_id
  sku_name                      = "standard"
  enable_rbac_authorization     = true
  purge_protection_enabled      = true
  soft_delete_retention_days    = 30
  public_network_access_enabled = true # nur für admin_ip (Terraform); Apps nutzen den Private Endpoint
  tags                          = local.tags

  network_acls {
    default_action = "Deny"
    bypass         = "AzureServices"
    ip_rules       = [var.admin_ip_cidr]
  }
}

resource "azurerm_private_endpoint" "kv" {
  name                = "pe-kv-${local.name}"
  location            = azurerm_resource_group.rg.location
  resource_group_name = azurerm_resource_group.rg.name
  subnet_id           = azurerm_subnet.pe.id
  tags                = local.tags

  private_service_connection {
    name                           = "kv"
    private_connection_resource_id = azurerm_key_vault.kv.id
    subresource_names              = ["vault"]
    is_manual_connection           = false
  }

  private_dns_zone_group {
    name                 = "kv"
    private_dns_zone_ids = [azurerm_private_dns_zone.kv.id]
  }
}

# Deployer darf Secrets schreiben (zeitlich: nur während Bereitstellung nötig -> PIM empfohlen)
resource "azurerm_role_assignment" "deployer_kv" {
  scope                = azurerm_key_vault.kv.id
  role_definition_name = "Key Vault Secrets Officer"
  principal_id         = data.azurerm_client_config.current.object_id
}

locals {
  kv_secrets = {
    "pg-admin-password"       = random_password.pg_admin.result
    "shop-database-url"       = "postgresql+psycopg://pgadmin:${random_password.pg_admin.result}@${azurerm_postgresql_flexible_server.db.fqdn}:5432/shop?sslmode=verify-full&sslrootcert=system"
    "pseudonym-key"           = random_password.pseudonym_key.result
    "sentiment-token"         = random_password.sentiment_token.result
    "keycloak-admin-password" = random_password.kc_admin.result
  }
}

resource "azurerm_key_vault_secret" "s" {
  for_each     = local.kv_secrets
  name         = each.key
  value        = each.value
  key_vault_id = azurerm_key_vault.kv.id
  content_type = "text/plain"
  depends_on   = [azurerm_role_assignment.deployer_kv]
}

# ================================================================ Datenbank
resource "azurerm_postgresql_flexible_server" "db" {
  name                          = "psql-${local.name}"
  location                      = azurerm_resource_group.rg.location
  resource_group_name           = azurerm_resource_group.rg.name
  version                       = "16"
  delegated_subnet_id           = azurerm_subnet.db.id
  private_dns_zone_id           = azurerm_private_dns_zone.postgres.id
  public_network_access_enabled = false
  administrator_login           = "pgadmin"
  administrator_password        = random_password.pg_admin.result
  sku_name                      = "B_Standard_B1ms"
  storage_mb                    = 32768
  backup_retention_days         = 14
  geo_redundant_backup_enabled  = false # Produktion: true (Notfallkonzept)
  tags                          = local.tags

  authentication {
    password_auth_enabled         = true
    active_directory_auth_enabled = false # Ausbaustufe: Entra-ID-Auth mit Managed Identity
  }

  lifecycle {
    ignore_changes = [zone]
  }

  depends_on = [azurerm_private_dns_zone_virtual_network_link.postgres]
}

resource "azurerm_postgresql_flexible_server_configuration" "cfg" {
  for_each = {
    "require_secure_transport"   = "on"
    "ssl_min_protocol_version"   = "TLSv1.2"
    "log_connections"            = "on"
    "log_disconnections"         = "on"
    "log_checkpoints"            = "on"
    "connection_throttle.enable" = "on"
  }
  name      = each.key
  server_id = azurerm_postgresql_flexible_server.db.id
  value     = each.value
}

resource "azurerm_postgresql_flexible_server_database" "dbs" {
  for_each  = toset(["shop", "keycloak"])
  name      = each.key
  server_id = azurerm_postgresql_flexible_server.db.id
  charset   = "UTF8"
  collation = "en_US.utf8"
}

# ===================================================== Registry & Identität
resource "azurerm_container_registry" "acr" {
  name                          = substr("acr${local.alnum}", 0, 50)
  location                      = azurerm_resource_group.rg.location
  resource_group_name           = azurerm_resource_group.rg.name
  sku                           = "Standard"
  admin_enabled                 = false # nur Entra-ID / Managed Identity
  public_network_access_enabled = true  # Premium + Private Endpoint für vollständige Isolation
  tags                          = local.tags
}

resource "azurerm_user_assigned_identity" "apps" {
  name                = "id-apps-${local.name}"
  location            = azurerm_resource_group.rg.location
  resource_group_name = azurerm_resource_group.rg.name
  tags                = local.tags
}

resource "azurerm_role_assignment" "apps_kv" {
  scope                = azurerm_key_vault.kv.id
  role_definition_name = "Key Vault Secrets User" # nur lesen
  principal_id         = azurerm_user_assigned_identity.apps.principal_id
}

resource "azurerm_role_assignment" "apps_acr" {
  scope                = azurerm_container_registry.acr.id
  role_definition_name = "AcrPull"
  principal_id         = azurerm_user_assigned_identity.apps.principal_id
}

# ============================================================ Container Apps
resource "azurerm_container_app_environment" "env" {
  name                           = "cae-${local.name}"
  location                       = azurerm_resource_group.rg.location
  resource_group_name            = azurerm_resource_group.rg.name
  log_analytics_workspace_id     = azurerm_log_analytics_workspace.law.id
  infrastructure_subnet_id       = azurerm_subnet.apps.id
  internal_load_balancer_enabled = false
  tags                           = local.tags

  workload_profile {
    name                  = "Consumption"
    workload_profile_type = "Consumption"
  }
}

resource "azurerm_container_app" "sentiment" {
  name                         = "sentiment"
  container_app_environment_id = azurerm_container_app_environment.env.id
  resource_group_name          = azurerm_resource_group.rg.name
  revision_mode                = "Single"
  workload_profile_name        = "Consumption"
  tags                         = local.tags

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.apps.id]
  }

  registry {
    server   = azurerm_container_registry.acr.login_server
    identity = azurerm_user_assigned_identity.apps.id
  }

  secret {
    name                = "sentiment-token"
    key_vault_secret_id = azurerm_key_vault_secret.s["sentiment-token"].versionless_id
    identity            = azurerm_user_assigned_identity.apps.id
  }

  template {
    min_replicas = 1
    max_replicas = 3

    container {
      name   = "sentiment"
      image  = "${azurerm_container_registry.acr.login_server}/sentiment-service:${var.image_tag}"
      cpu    = 1.0
      memory = "2Gi"

      env {
        name  = "SENTIMENT_BACKEND"
        value = var.sentiment_backend
      }
      env {
        name        = "SENTIMENT_TOKEN"
        secret_name = "sentiment-token"
      }

      liveness_probe {
        transport = "HTTP"
        port      = 8001
        path      = "/health"
      }
    }
  }

  # Nur innerhalb der Container-Apps-Umgebung erreichbar
  ingress {
    external_enabled = false
    target_port      = 8001
    transport        = "http"
    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  depends_on = [azurerm_role_assignment.apps_kv, azurerm_role_assignment.apps_acr]
}

resource "azurerm_container_app" "keycloak" {
  name                         = "keycloak"
  container_app_environment_id = azurerm_container_app_environment.env.id
  resource_group_name          = azurerm_resource_group.rg.name
  revision_mode                = "Single"
  workload_profile_name        = "Consumption"
  tags                         = local.tags

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.apps.id]
  }

  registry {
    server   = azurerm_container_registry.acr.login_server
    identity = azurerm_user_assigned_identity.apps.id
  }

  secret {
    name                = "db-password"
    key_vault_secret_id = azurerm_key_vault_secret.s["pg-admin-password"].versionless_id
    identity            = azurerm_user_assigned_identity.apps.id
  }
  secret {
    name                = "admin-password"
    key_vault_secret_id = azurerm_key_vault_secret.s["keycloak-admin-password"].versionless_id
    identity            = azurerm_user_assigned_identity.apps.id
  }

  template {
    min_replicas = 1
    max_replicas = 1

    container {
      name   = "keycloak"
      image  = "${azurerm_container_registry.acr.login_server}/keycloak:${var.image_tag}"
      cpu    = 1.0
      memory = "2Gi"

      env {
        name  = "KC_DB_URL"
        value = "jdbc:postgresql://${azurerm_postgresql_flexible_server.db.fqdn}:5432/keycloak?sslmode=require"
      }
      env {
        name  = "KC_DB_USERNAME"
        value = "pgadmin"
      }
      env {
        name        = "KC_DB_PASSWORD"
        secret_name = "db-password"
      }
      env {
        name  = "KC_BOOTSTRAP_ADMIN_USERNAME"
        value = "kc-admin"
      }
      env {
        name        = "KC_BOOTSTRAP_ADMIN_PASSWORD"
        secret_name = "admin-password"
      }
      env {
        name  = "KC_HOSTNAME"
        value = "https://${local.kc_fqdn}/auth"
      }
      env {
        name  = "KC_HTTP_ENABLED"
        value = "true"
      }
      env {
        name  = "KC_PROXY_HEADERS"
        value = "xforwarded"
      }

      readiness_probe {
        transport = "HTTP"
        port      = 9000
        path      = "/auth/health/ready"
      }
    }
  }

  ingress {
    external_enabled           = true
    target_port                = 8080
    transport                  = "auto"
    allow_insecure_connections = false
    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  depends_on = [azurerm_role_assignment.apps_kv, azurerm_role_assignment.apps_acr, azurerm_postgresql_flexible_server_database.dbs]
}

resource "azurerm_container_app" "shop_api" {
  name                         = "shop-api"
  container_app_environment_id = azurerm_container_app_environment.env.id
  resource_group_name          = azurerm_resource_group.rg.name
  revision_mode                = "Single"
  workload_profile_name        = "Consumption"
  tags                         = local.tags

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.apps.id]
  }

  registry {
    server   = azurerm_container_registry.acr.login_server
    identity = azurerm_user_assigned_identity.apps.id
  }

  dynamic "secret" {
    for_each = toset(["shop-database-url", "pseudonym-key", "sentiment-token"])
    content {
      name                = secret.value
      key_vault_secret_id = azurerm_key_vault_secret.s[secret.value].versionless_id
      identity            = azurerm_user_assigned_identity.apps.id
    }
  }

  template {
    min_replicas = 1
    max_replicas = 5

    container {
      name   = "shop-api"
      image  = "${azurerm_container_registry.acr.login_server}/shop-api:${var.image_tag}"
      cpu    = 0.5
      memory = "1Gi"

      env {
        name  = "APP_ENV"
        value = "production"
      }
      env {
        name        = "DATABASE_URL"
        secret_name = "shop-database-url"
      }
      env {
        name        = "PSEUDONYM_KEY"
        secret_name = "pseudonym-key"
      }
      env {
        name        = "SENTIMENT_TOKEN"
        secret_name = "sentiment-token"
      }
      env {
        name  = "SENTIMENT_URL"
        value = "https://sentiment.internal.${local.apps_domain}"
      }
      env {
        name  = "OIDC_ISSUER"
        value = local.issuer
      }
      env {
        name  = "OIDC_JWKS_URL"
        value = "${local.issuer}/protocol/openid-connect/certs"
      }
      env {
        name  = "OIDC_AUDIENCE"
        value = "shop-api"
      }

      liveness_probe {
        transport = "HTTP"
        port      = 8000
        path      = "/health"
      }
      readiness_probe {
        transport = "HTTP"
        port      = 8000
        path      = "/health"
      }
    }

    http_scale_rule {
      name                = "http"
      concurrent_requests = "50"
    }
  }

  ingress {
    external_enabled           = true
    target_port                = 8000
    transport                  = "auto"
    allow_insecure_connections = false
    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  depends_on = [azurerm_role_assignment.apps_kv, azurerm_role_assignment.apps_acr]
}

# Lösch-Job nach Löschkonzept (docs/04, 4.6): täglich, nur DATABASE_URL (Least Privilege).
# Exit-Code != 0 (z. B. gebrochene Audit-Kette) erscheint als fehlgeschlagene Ausführung
# in Log Analytics und löst den Alarm aus.
resource "azurerm_container_app_job" "retention" {
  name                         = "job-retention"
  location                     = azurerm_resource_group.rg.location
  resource_group_name          = azurerm_resource_group.rg.name
  container_app_environment_id = azurerm_container_app_environment.env.id
  workload_profile_name        = "Consumption"
  replica_timeout_in_seconds   = 1800
  replica_retry_limit          = 0 # bei Fehler nicht blind wiederholen, sondern untersuchen
  tags                         = local.tags

  schedule_trigger_config {
    cron_expression          = var.retention_cron
    parallelism              = 1
    replica_completion_count = 1
  }

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.apps.id]
  }

  registry {
    server   = azurerm_container_registry.acr.login_server
    identity = azurerm_user_assigned_identity.apps.id
  }

  secret {
    name                = "shop-database-url"
    key_vault_secret_id = azurerm_key_vault_secret.s["shop-database-url"].versionless_id
    identity            = azurerm_user_assigned_identity.apps.id
  }

  template {
    container {
      name    = "retention"
      image   = "${azurerm_container_registry.acr.login_server}/shop-api:${var.image_tag}"
      command = ["python", "-m", "app.retention"]
      cpu     = 0.25
      memory  = "0.5Gi"

      env {
        name        = "DATABASE_URL"
        secret_name = "shop-database-url"
      }
      env {
        name  = "ORDER_RETENTION_DAYS"
        value = tostring(var.order_retention_days)
      }
      env {
        name  = "AUDIT_RETENTION_DAYS"
        value = tostring(var.audit_retention_days)
      }
    }
  }

  depends_on = [azurerm_role_assignment.apps_kv, azurerm_role_assignment.apps_acr]
}

# ======================================================= Diagnose / Audit-Logs
resource "azurerm_monitor_diagnostic_setting" "kv" {
  name                       = "diag-kv"
  target_resource_id         = azurerm_key_vault.kv.id
  log_analytics_workspace_id = azurerm_log_analytics_workspace.law.id

  enabled_log {
    category_group = "audit"
  }
  enabled_metric {
    category = "AllMetrics"
  }
}

resource "azurerm_monitor_diagnostic_setting" "db" {
  name                       = "diag-db"
  target_resource_id         = azurerm_postgresql_flexible_server.db.id
  log_analytics_workspace_id = azurerm_log_analytics_workspace.law.id

  enabled_log {
    category = "PostgreSQLLogs"
  }
  enabled_metric {
    category = "AllMetrics"
  }
}




