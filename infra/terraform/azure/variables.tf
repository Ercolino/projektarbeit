variable "subscription_id" {
  description = "Azure Subscription ID"
  type        = string
}

variable "location" {
  description = "Azure-Region (EU für DSGVO, kein Drittlandtransfer)"
  type        = string
  default     = "germanywestcentral"

  validation {
    condition     = contains(["germanywestcentral", "westeurope", "northeurope", "swedencentral", "francecentral"], var.location)
    error_message = "Nur EU-Regionen sind zulässig (Datenschutzkonzept)."
  }
}

variable "prefix" {
  description = "Namenspräfix der Ressourcen"
  type        = string
  default     = "revshop"
}

variable "admin_ip_cidr" {
  description = "Öffentliche IP/CIDR des Administrators (Zugriff auf Key Vault für Terraform)"
  type        = string
}

variable "image_tag" {
  description = "Container-Image-Tag (z. B. Git-Commit-SHA, niemals 'latest')"
  type        = string

  validation {
    condition     = var.image_tag != "latest"
    error_message = "'latest' ist nicht erlaubt (Reproduzierbarkeit/Supply-Chain)."
  }
}

variable "sentiment_backend" {
  description = "lexicon | transformers | llm"
  type        = string
  default     = "lexicon"

  validation {
    condition     = contains(["lexicon", "transformers", "llm"], var.sentiment_backend)
    error_message = "Ungültiges Sentiment-Backend."
  }
}

variable "log_retention_days" {
  description = "Aufbewahrung der Logs (Löschkonzept beachten)"
  type        = number
  default     = 90
}

variable "retention_cron" {
  description = "Zeitplan des Lösch-Jobs (UTC)"
  type        = string
  default     = "30 2 * * *"
}

variable "order_retention_days" {
  description = "Aufbewahrung von Bestellungen (§ 257 HGB / § 147 AO)"
  type        = number
  default     = 2922
  validation {
    condition     = var.order_retention_days >= 2190
    error_message = "Bestellungen müssen mindestens 6 Jahre (2190 Tage) aufbewahrt werden."
  }
}

variable "audit_retention_days" {
  description = "Aufbewahrung des Audit-Logs (Löschkonzept)"
  type        = number
  default     = 365
  validation {
    condition     = var.audit_retention_days >= 180
    error_message = "Audit-Log muss mindestens 180 Tage aufbewahrt werden."
  }
}

variable "tags" {
  type    = map(string)
  default = {}
}

