# -*- coding: utf-8 -*-
# Copyright (c) 2016-present, CloudZero, Inc. All rights reserved.
# Licensed under the BSD-style license. See LICENSE file in the project root for full license information.
"""Parity checks between the IAM permissions that each provisioning method grants.

CloudFormation (``services/account_type``) and the current Terraform module (``terraform/cloudzero-aws``)
must give the CloudZero role the same permissions. ``policies/*.json`` documents the CloudFormation
policies and must agree with them too.

The deprecated Terraform modules ``cloudzero-payer`` and ``cloudzero-resource`` are not checked.
"""
import json
from pathlib import Path

import hcl2
import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
CFN_DIR = ROOT / "services" / "account_type"
TF_MAIN = ROOT / "terraform" / "cloudzero-aws" / "main.tf"
POLICIES_DIR = ROOT / "policies"

SELF_INSPECTION_POLICIES_SID = "CZTier2SelfInspectionPolicies20260420"

# Statements whose Resource is built differently by design. Their Sid, Effect and Action must still match.
#   CZTier0BillingBucket: CloudFormation gets every CUR bucket ARN from the discovery Lambda;
#     Terraform uses the one bucket from `cur_bucket_name` / `create_cur`.
#   CZTier2SelfInspection: CloudFormation uses `arn:aws:iam::*:role/cloudzero/*`; Terraform uses
#     the current account ID and `var.role_path`. Both resolve to the CloudZero role in this account.
RESOURCE_SCOPE_EXCEPTIONS = {
    "CZTier0BillingBucket20260420",
    "CZTier2SelfInspection20260420",
}

ACCOUNT_TYPES = {
    # account type -> (CloudFormation template, policies JSON, Terraform is_management)
    "master_payer": ("master_payer.yaml", "master_payer.json", True),
    "resource_owner": ("resource_owner.yaml", "resource_owner.json", False),
}


# --------------------------------------------------------------------------------------------------
# Loaders
# --------------------------------------------------------------------------------------------------
class _CfnLoader(yaml.SafeLoader):
    """SafeLoader that keeps CloudFormation intrinsic functions (!Ref, !Sub, ...) as tagged values."""


def _construct_intrinsic(loader, suffix, node):
    if isinstance(node, yaml.ScalarNode):
        value = loader.construct_scalar(node)
    elif isinstance(node, yaml.SequenceNode):
        value = loader.construct_sequence(node, deep=True)
    else:
        value = loader.construct_mapping(node, deep=True)
    return {f"!{suffix}": value}


_CfnLoader.add_multi_constructor("!", _construct_intrinsic)


def _as_list(value):
    return value if isinstance(value, list) else [value]


def _statement(effect, actions, resources):
    return {
        "Effect": effect,
        "Action": sorted(_as_list(actions)),
        "Resource": sorted(json.dumps(r, sort_keys=True) if not isinstance(r, str) else r for r in _as_list(resources)),
    }


def load_cfn(template):
    """Return (statements by Sid, managed policy ARNs) for the CloudZero role in a CloudFormation template."""
    doc = yaml.load((CFN_DIR / template).read_text(), Loader=_CfnLoader)
    resources = doc["Resources"]
    managed = set(resources["Role"]["Properties"]["ManagedPolicyArns"])
    statements = {
        s["Sid"]: _statement(s["Effect"], s["Action"], s["Resource"])
        for s in resources["RolePolicy"]["Properties"]["PolicyDocument"]["Statement"]
    }
    return statements, managed


def load_policies_json(name):
    doc = json.loads((POLICIES_DIR / name).read_text())
    return {s["Sid"]: _statement(s["Effect"], s["Action"], s["Resource"]) for s in doc["Statement"]}


def _unquote(value):
    if isinstance(value, str) and len(value) >= 2 and value[0] == value[-1] == '"':
        return value[1:-1]
    return value


def _unquote_keys(value):
    """python-hcl2 keeps quotes around block labels and string literals; remove them."""
    if isinstance(value, dict):
        return {_unquote(k): _unquote_keys(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_unquote_keys(v) for v in value]
    return _unquote(value)


def load_terraform(is_management):
    """Return (statements by Sid, managed policy ARNs) for the CloudZero role in terraform/cloudzero-aws."""
    with TF_MAIN.open() as f:
        tf = _unquote_keys(hcl2.load(f))

    documents = {}
    for block in tf["data"]:
        documents.update(block.get("aws_iam_policy_document", {}))
    policy = documents["cloudzero"]

    raw = list(policy.get("statement", []))
    for dynamic in policy.get("dynamic", []):
        for dyn in dynamic.values():
            # The only dynamic statement is gated on `local.is_management`.
            assert "local.is_management" in dyn["for_each"], f"unexpected dynamic statement: {dyn['for_each']}"
            if is_management:
                raw.extend(dyn["content"])

    statements = {s["sid"]: _statement(s["effect"], s["actions"], s["resources"]) for s in raw}

    managed = set()
    for block in tf["resource"]:
        for name, attachment in block.get("aws_iam_role_policy_attachment", {}).items():
            if "for_each" not in attachment:  # skip the customer-supplied `additional_managed_policy_arns`
                managed.add(attachment["policy_arn"])
    return statements, managed


def _without_resource(statement):
    return {k: v for k, v in statement.items() if k != "Resource"}


# --------------------------------------------------------------------------------------------------
# Tests
# --------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("account_type", ACCOUNT_TYPES)
def test_terraform_statements_match_cloudformation(account_type):
    template, _, is_management = ACCOUNT_TYPES[account_type]
    cfn, _ = load_cfn(template)
    tf, _ = load_terraform(is_management)

    assert set(tf) == set(cfn), (
        f"Sid mismatch: only in CloudFormation {sorted(set(cfn) - set(tf))}, "
        f"only in Terraform {sorted(set(tf) - set(cfn))}"
    )
    for sid in cfn:
        if sid in RESOURCE_SCOPE_EXCEPTIONS:
            assert _without_resource(tf[sid]) == _without_resource(cfn[sid]), sid
        else:
            assert tf[sid] == cfn[sid], sid


@pytest.mark.parametrize("account_type", ACCOUNT_TYPES)
def test_terraform_managed_policies_match_cloudformation(account_type):
    template, _, is_management = ACCOUNT_TYPES[account_type]
    _, cfn_managed = load_cfn(template)
    _, tf_managed = load_terraform(is_management)
    assert tf_managed == cfn_managed


@pytest.mark.parametrize("account_type", ACCOUNT_TYPES)
def test_policies_json_matches_cloudformation(account_type):
    template, policy_json, _ = ACCOUNT_TYPES[account_type]
    cfn, _ = load_cfn(template)
    documented = load_policies_json(policy_json)

    assert set(documented) == set(cfn), (
        f"Sid mismatch: only in CloudFormation {sorted(set(cfn) - set(documented))}, "
        f"only in policies/{policy_json} {sorted(set(documented) - set(cfn))}"
    )
    for sid in cfn:
        assert _without_resource(documented[sid]) == _without_resource(cfn[sid]), sid


def test_managed_json_matches_cloudformation():
    documented = {p["arn"] for p in json.loads((POLICIES_DIR / "managed.json").read_text())["policies"]}
    for template, _, _ in ACCOUNT_TYPES.values():
        _, cfn_managed = load_cfn(template)
        assert documented == cfn_managed, template


@pytest.mark.parametrize("account_type", ACCOUNT_TYPES)
def test_self_inspection_covers_attached_managed_policies(account_type):
    template, _, is_management = ACCOUNT_TYPES[account_type]
    for statements, managed in (load_cfn(template), load_terraform(is_management)):
        assert set(statements[SELF_INSPECTION_POLICIES_SID]["Resource"]) == managed
