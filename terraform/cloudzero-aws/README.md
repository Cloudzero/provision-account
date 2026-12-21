# CloudZero AWS Account Connection — Terraform Module

Connects an AWS account to CloudZero by creating the cross-account IAM role and (optionally) a Cost and Usage Report. It supports both management (payer) and member accounts, and gives the role the same permissions as the CloudFormation templates. It replaces the `cloudzero-payer` and `cloudzero-resource` modules, which were removed in release 1.0.102 (see [Migration](#migration-from-the-removed-modules)).

## Usage

### Member / Resource Account

```hcl
module "cloudzero" {
  source      = "path/to/cloudzero-aws"
  external_id = "your-external-id"
}
```

### Management / Payer Account (new CUR)

```hcl
module "cloudzero" {
  source      = "path/to/cloudzero-aws"
  external_id = "your-external-id"
  create_cur  = true
}
```

### Management / Payer Account (existing CUR bucket)

```hcl
module "cloudzero" {
  source          = "path/to/cloudzero-aws"
  external_id     = "your-external-id"
  cur_bucket_name = "my-existing-cur-bucket"
}
```

## Prerequisites

1. Obtain your CloudZero external ID from the [manual account connection page](https://app.cloudzero.com/organization/connections/new/aws/resource/manual).
2. If using `create_cur = true`, the AWS provider must target **us-east-1** (CUR report definitions can only be created in us-east-1).

## After Applying

After `terraform apply`, you must complete the connection in the CloudZero UI:

1. Go to **Organization > Onboard Accounts > Manual**
2. Enter the role ARN from the `role_arn` output
3. Click **Connect**

> This manual step will be eliminated when the CloudZero Terraform provider is available, enabling automatic account registration via the CloudZero API.

## IAM Permissions

This module creates a read-only IAM role with permissions matching the CloudZero CloudFormation onboarding template. Permissions are organized into three tiers:

### Tier 0 — Cost and usage data ingestion

Core permissions required for CloudZero to function:

- Billing data access (CUR, Cost Explorer, billing, invoicing, payments, tax, BCM Data Exports)
- Reserved capacity (EC2, RDS, DynamoDB, ElastiCache, OpenSearch, Redshift)
- Savings Plans

S3 CUR bucket access is included for management accounts only.

### Tier 1 — Cost optimization signals

- Budgets
- Billing Conductor (enterprise chargeback)
- Pricing and BCM Pricing Calculator
- Organizations, resource groups, and tagging metadata
- Compute Optimizer (rightsizing recommendations)
- Cost Optimization Hub
- Trusted Advisor and AWS Health
- Container Insights (CloudWatch Logs)

### Tier 2 — Operational visibility

- CloudTrail (including LookupEvents)
- Service Quotas
- CloudWatch metrics
- CloudFormation read access
- IAM self-inspection (scoped to `role/cloudzero/*` — allows CloudZero to read its own role and attached policies for transparency)
- IAM access review (`iam:GetAccountAuthorizationDetails` on `*` — the review of access permissions to ensure CloudZero can operate correctly within your AWS environment)

### Managed policies

- `AWSBillingReadOnlyAccess`
- `ViewOnlyAccess`
- `ComputeOptimizerReadOnlyAccess`
- `CloudWatchReadOnlyAccess`

## Inputs

| Name | Type | Default | Required | Description |
|------|------|---------|----------|-------------|
| `external_id` | `string` | — | yes | CloudZero external ID for cross-account trust |
| `create_cur` | `bool` | `false` | no | Create S3 bucket and CUR report definition |
| `cur_bucket_name` | `string` | `""` | no | Existing CUR bucket name (mutually exclusive with `create_cur`) |
| `role_name` | `string` | `"cloudzero-access"` | no | IAM role name |
| `role_path` | `string` | `"/cloudzero/"` | no | IAM role path (must be `/cloudzero/` for self-inspection to work) |
| `permissions_boundary` | `string` | `null` | no | Permissions boundary ARN |
| `tags` | `map(string)` | `{}` | no | Tags for all resources |
| `additional_managed_policy_arns` | `list(string)` | `[]` | no | Extra managed policies to attach |

See `variables.tf` for the full list of CUR configuration variables.

## Outputs

| Name | Description |
|------|-------------|
| `role_arn` | ARN of the CloudZero cross-account IAM role |
| `role_name` | Name of the IAM role |
| `role_id` | Unique ID of the IAM role |
| `account_id` | AWS account ID |
| `is_management_account` | Whether configured as management account |
| `cur_bucket_name` | CUR bucket name (null for member accounts) |
| `cur_bucket_arn` | CUR bucket ARN (null if not created by this module) |
| `cur_report_name` | CUR report name (null if not created by this module) |

## Migration from the Removed Modules

The `cloudzero-payer` and `cloudzero-resource` modules were removed in release 1.0.102. The last release that has them is [1.0.101](https://github.com/Cloudzero/provision-account/tree/1.0.101/terraform). A configuration that still uses them can pin `?ref=1.0.101` until it migrates, but that release does not get new permissions.

### 1. Change the module block

From `cloudzero-payer`:

```hcl
# Old
module "cloudzero" {
  source                = "git::https://github.com/Cloudzero/provision-account.git//terraform/cloudzero-payer"
  cloudzero_external_id = "your-id"
  AWS_CUR_bucket        = "your-bucket"
}

# New
module "cloudzero" {
  source          = "git::https://github.com/Cloudzero/provision-account.git//terraform/cloudzero-aws"
  external_id     = "your-id"
  cur_bucket_name = "your-bucket"
}
```

From `cloudzero-resource`:

```hcl
# Old
module "cloudzero" {
  source                = "git::https://github.com/Cloudzero/provision-account.git//terraform/cloudzero-resource"
  cloudzero_external_id = "your-id"
}

# New
module "cloudzero" {
  source      = "git::https://github.com/Cloudzero/provision-account.git//terraform/cloudzero-aws"
  external_id = "your-id"
}
```

### 2. Move the existing resources in the Terraform state

Three resources have different addresses in `cloudzero-aws`. Move them in the state **before** you run `terraform apply`. If you do not, Terraform deletes and creates objects that have the same names in AWS, in no fixed order, and the role can lose its inline policy or managed policies. Replace `module.cloudzero` with the name of your module block:

```bash
terraform state mv 'module.cloudzero.aws_iam_role_policy.CloudZero' 'module.cloudzero.aws_iam_role_policy.cloudzero'
terraform state mv 'module.cloudzero.aws_iam_role_policy_attachment.compute_optimizer_access' 'module.cloudzero.aws_iam_role_policy_attachment.compute_optimizer'
terraform state mv 'module.cloudzero.aws_iam_role_policy_attachment.view_only_access' 'module.cloudzero.aws_iam_role_policy_attachment.view_only'
```

Then run `terraform plan`. Expect an in-place update of the inline policy and two new attachments (`AWSBillingReadOnlyAccess`, `CloudWatchReadOnlyAccess`), which the removed modules did not attach. The plan must not replace `aws_iam_role.cloudzero`.

### 3. Check the role path

The role name (`cloudzero-access`) and the inline policy name (`cloudzero-access-policy`) do not change. The role path is `/cloudzero/` in `cloudzero-aws`, and in the removed modules from release 1.0.92. If you last applied a removed module **before 1.0.92**, your role has the path `/`. An IAM role path is immutable, so Terraform replaces the role and its ARN changes. After `terraform apply`, enter the new role ARN (output `role_arn`) at **Organization > Onboard Accounts > Manual** in CloudZero.
