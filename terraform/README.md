# CloudZero Account Provisioning Terraform Templates for AWS

## Recommended: `cloudzero-aws` Module

Use the unified [`cloudzero-aws`](cloudzero-aws/) module for all AWS account types:

```hcl
# Member / resource account
module "cloudzero" {
  source      = "path/to/cloudzero-aws"
  external_id = "your-external-id"
}

# Management / payer account (creates CUR automatically)
module "cloudzero" {
  source      = "path/to/cloudzero-aws"
  external_id = "your-external-id"
  create_cur  = true
}

# Management / payer account (existing CUR bucket)
module "cloudzero" {
  source          = "path/to/cloudzero-aws"
  external_id     = "your-external-id"
  cur_bucket_name = "my-existing-cur-bucket"
}
```

See the [cloudzero-aws README](cloudzero-aws/README.md) for full documentation, inputs, outputs, examples, and migration instructions.

## Prerequisites

1. Obtain your CloudZero external ID from the [manual account connection page](https://app.cloudzero.com/organization/connections/new/aws/resource/manual).
2. If using `create_cur = true`, the AWS provider must target **us-east-1**.

## After Applying

After `terraform apply`, complete the connection in the CloudZero UI by entering the role ARN output at **Organization > Onboard Accounts > Manual**.

## Permission Parity with CloudFormation

The `cloudzero-aws` module gives the CloudZero role the same permissions as the CloudFormation templates in `services/account_type/`. CI enforces this with `make test-policy-parity`. See [policies/README.md](../policies/README.md#parity-check).

## Removed Modules

The `cloudzero-payer` and `cloudzero-resource` modules were removed in release 1.0.102. Use `cloudzero-aws` for all account types. To migrate, follow [Migration from the Removed Modules](cloudzero-aws/README.md#migration-from-the-removed-modules).
