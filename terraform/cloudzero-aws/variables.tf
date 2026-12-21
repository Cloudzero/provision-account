# ---------------------------------------------------------------------------------------------------------------------
# Required
# ---------------------------------------------------------------------------------------------------------------------

variable "external_id" {
  type        = string
  sensitive   = true
  description = "The CloudZero-provided external ID for cross-account role assumption. Found at https://app.cloudzero.com/organization/connections/new/aws/resource/manual"

  validation {
    condition     = length(var.external_id) >= 16 && length(var.external_id) <= 1224
    error_message = "external_id must be the CloudZero-provided value (between 16 and 1224 characters). An empty or short value defeats the cross-account confused-deputy protection."
  }
}

# ---------------------------------------------------------------------------------------------------------------------
# CUR Toggle
# ---------------------------------------------------------------------------------------------------------------------

variable "create_cur" {
  type        = bool
  default     = false
  description = "When true, creates an S3 bucket and CUR report definition. Use for management/payer accounts that do not yet have a CUR configured. Mutually exclusive with cur_bucket_name."
}

variable "cur_bucket_name" {
  type        = string
  default     = ""
  description = "Name of an existing S3 bucket containing CUR data. When set, the IAM role gets S3 read access to this bucket. Use for management/payer accounts with an existing CUR. Mutually exclusive with create_cur."

  validation {
    condition     = var.cur_bucket_name == "" || can(regex("^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$", var.cur_bucket_name))
    error_message = "Must be a valid S3 bucket name."
  }
}

# ---------------------------------------------------------------------------------------------------------------------
# CUR Configuration (only when create_cur = true)
# ---------------------------------------------------------------------------------------------------------------------

variable "cur_report_name" {
  type        = string
  default     = "cloudzero-cur-hourly-csv"
  description = "Name for the CUR report definition."
}

variable "cur_s3_prefix" {
  type        = string
  default     = "cloudzero"
  description = "S3 key prefix for CUR report files."
}

variable "cur_bucket_name_prefix" {
  type        = string
  default     = "cz-cur"
  description = "Prefix for the auto-generated CUR S3 bucket name. A random suffix is appended."
}

variable "cur_bucket_lifecycle_days" {
  type        = number
  default     = null
  description = "Number of days before CUR objects expire. Set to null to disable lifecycle expiration."
}

variable "cur_bucket_force_destroy" {
  type        = bool
  default     = false
  description = "Allow Terraform to destroy the CUR S3 bucket even if it contains objects. Use with caution — billing data is not recoverable."
}

# ---------------------------------------------------------------------------------------------------------------------
# IAM Configuration
# ---------------------------------------------------------------------------------------------------------------------

variable "role_name" {
  type        = string
  default     = "cloudzero-access"
  description = "Name of the IAM role to create for CloudZero cross-account access."
}

variable "role_path" {
  type        = string
  default     = "/cloudzero/"
  description = "IAM role path. Must begin and end with '/'. Keep the default '/cloudzero/': the self-inspection permissions are scoped to role/cloudzero/*, the same as the CloudFormation templates."

  validation {
    condition     = can(regex("^/.*/$", var.role_path))
    error_message = "role_path must begin and end with '/' (e.g. '/cloudzero/')."
  }
}

variable "cloudzero_account_id" {
  type        = string
  default     = "061190967865"
  description = "The CloudZero AWS account ID that will assume the cross-account role. Override only if directed by CloudZero support."
}

variable "connectors_account_id" {
  type        = string
  default     = "559846027439"
  description = "Additional CloudZero AWS account ID that will assume the cross-account role."
}

variable "permissions_boundary" {
  type        = string
  default     = null
  description = "ARN of an IAM permissions boundary to attach to the CloudZero role."
}

variable "tags" {
  type        = map(string)
  default     = {}
  description = "Tags to apply to all created AWS resources."
}

# ---------------------------------------------------------------------------------------------------------------------
# Extensibility
# ---------------------------------------------------------------------------------------------------------------------

variable "additional_managed_policy_arns" {
  type        = list(string)
  default     = []
  description = "Additional AWS managed policy ARNs to attach to the CloudZero role."
}
