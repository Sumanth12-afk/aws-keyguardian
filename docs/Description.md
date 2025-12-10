AWS KeyGuardian – EC2 Key Pair Lifecycle Manager

## What the Solution Does

KeyGuardian automates the detection, rotation, validation, and cleanup of EC2 key pairs to maintain secure access hygiene.

## Why It Exists

Organizations often accumulate:

- Unused SSH keys
- Keys with unknown owners
- Old keys still attached to instances

This creates serious security vulnerabilities.

KeyGuardian eliminates these risks through automatic governance.

## Use Cases

- Security-critical AWS environments
- Teams with frequent EC2 deployments
- Environments needing strict key rotation policies
- Organizations preparing for audits

## High-Level Architecture

- CloudTrail monitors key events
- EventBridge triggers lifecycle workflow
- Lambda validates and rotates keys
- DynamoDB stores key metadata
- Slack/SNS sends security alerts

## Features

- Automatic unused key detection
- Key rotation workflows
- Key validity checks
- Owner and tag validation
- Detailed security logging

## Benefits

- Stronger security posture
- Reduced attack surface
- Automated governance
- Audit-ready access control

## Business Problem It Solves

SSH key mismanagement is one of the most common cloud security failures. This system ensures that only valid, authorized keys exist in your environment.

## How It Works (Non-Code Workflow)

CloudTrail detects new or existing key events. KeyGuardian checks if the key is valid and needed. Unused or old keys are rotated or cleaned. Reports and alerts are generated.

## Additional Explanation

KeyGuardian supports tiered retention and custom tagging rules to match internal security policies.
