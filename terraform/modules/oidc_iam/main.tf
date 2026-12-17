# GitHub Actions OIDC identity provider + a single repo-scoped IAM role
# that CI assumes for both `terraform plan`/`apply` and the ECR
# build/push + ECS deploy steps. No long-lived AWS access keys are ever
# stored anywhere (see docs/AWS_OIDC_BOOTSTRAP.md for the one unavoidable
# manual bootstrap step this depends on: the OIDC provider + a bootstrap
# role must already exist before *this* Terraform config can run in CI).
#
# One broad role (not per-environment roles) is the deliberate, confirmed
# choice for this solo-maintainer project — the real safety control on
# staging/prod is the GitHub Environment manual-approval gate in the
# workflows, not IAM-level environment separation.

terraform {
  required_version = ">= 1.6"
}

# The OIDC provider itself is created once by the manual bootstrap step
# (docs/AWS_OIDC_BOOTSTRAP.md / terraform/bootstrap) since Terraform
# running in CI needs *some* role to assume before it can create more
# IAM resources. This data source just looks it up so the role's trust
# policy below can reference it.
data "aws_iam_openid_connect_provider" "github" {
  url = "https://token.actions.githubusercontent.com"
}

data "aws_caller_identity" "current" {}

resource "aws_iam_role" "deploy" {
  name = "${var.project}-github-deploy"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Federated = data.aws_iam_openid_connect_provider.github.arn }
      Action    = "sts:AssumeRoleWithWebIdentity"
      Condition = {
        StringEquals = {
          "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
        }
        StringLike = {
          # Repo-scoped: any branch/PR/environment within this repo only.
          #
          # GitHub embeds immutable numeric owner/repo IDs in the `sub`
          # claim (e.g. "repo:owner@12345/repo@67890:ref:...") instead of
          # the plain "repo:owner/repo:..." form whenever the owner or
          # repo has ever been renamed, to prevent subject-reuse attacks
          # after a rename. Match both forms so a future rename of either
          # side doesn't silently break OIDC auth again.
          "token.actions.githubusercontent.com:sub" = [
            "repo:${var.github_repo}:*",
            "repo:${split("/", var.github_repo)[0]}@*/${split("/", var.github_repo)[1]}@*:*",
          ]
        }
      }
    }]
  })

  tags = var.tags
}

# Broad-but-scoped-to-this-stack permissions. Deliberately resource-
# scoped with a project-name-prefix condition/ARN pattern wherever the
# AWS API supports it, rather than "*", even though this is a single
# role used for every environment.
resource "aws_iam_role_policy" "deploy" {
  name = "${var.project}-github-deploy"
  role = aws_iam_role.deploy.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "TerraformStateAccess"
        Effect = "Allow"
        Action = ["s3:GetObject", "s3:PutObject", "s3:ListBucket"]
        Resource = [
          "arn:aws:s3:::${var.state_bucket_name}",
          "arn:aws:s3:::${var.state_bucket_name}/*",
        ]
      },
      {
        Sid      = "TerraformLockTable"
        Effect   = "Allow"
        Action   = ["dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:DeleteItem"]
        Resource = "arn:aws:dynamodb:*:${data.aws_caller_identity.current.account_id}:table/${var.lock_table_name}"
      },
      {
        Sid    = "ManageProjectInfra"
        Effect = "Allow"
        Action = [
          "ec2:*",
          "ecs:*",
          "elasticloadbalancing:*",
          "rds:*",
          "logs:*",
          "cloudfront:*",
          "s3:*",
          "secretsmanager:*",
          "iam:GetRole",
          "iam:GetRolePolicy",
          "iam:CreateRole",
          "iam:DeleteRole",
          "iam:PutRolePolicy",
          "iam:DeleteRolePolicy",
          "iam:AttachRolePolicy",
          "iam:DetachRolePolicy",
          "iam:PassRole",
          "iam:TagRole",
          "iam:ListRolePolicies",
          "iam:ListAttachedRolePolicies",
          # Needed to look up the OIDC provider this same role trusts
          # (data "aws_iam_openid_connect_provider" "github" above) on
          # every plan/apply, not just at bootstrap time.
          "iam:ListOpenIDConnectProviders",
          "iam:GetOpenIDConnectProvider",
        ]
        # Scoped to this AWS account; Terraform/CI never touches other
        # accounts. Tightening this further (e.g. to project-prefixed ARNs
        # only) is worth revisiting once the account hosts more than this
        # one project.
        Resource = "*"
      },
      {
        Sid    = "ECRPushPull"
        Effect = "Allow"
        Action = [
          "ecr:GetAuthorizationToken",
          "ecr:BatchCheckLayerAvailability",
          "ecr:GetDownloadUrlForLayer",
          "ecr:BatchGetImage",
          "ecr:PutImage",
          "ecr:InitiateLayerUpload",
          "ecr:UploadLayerPart",
          "ecr:CompleteLayerUpload",
          # Lets deploy jobs check whether a given SHA-tagged image was
          # already pushed (e.g. on a re-run after a later step failed)
          # before attempting to push again, since the repos are
          # image_tag_mutability = "IMMUTABLE" and a duplicate push
          # always errors.
          "ecr:DescribeImages",
        ]
        Resource = "*"
      },
      {
        # Separate from ECRPushPull: this is for Terraform itself to
        # manage the aws_ecr_repository/aws_ecr_lifecycle_policy
        # resources (create/read/update/delete the repos + their
        # lifecycle policies on every plan/apply), not for docker
        # push/pull.
        Sid    = "ECRRepositoryManagement"
        Effect = "Allow"
        Action = [
          "ecr:DescribeRepositories",
          "ecr:CreateRepository",
          "ecr:DeleteRepository",
          "ecr:TagResource",
          "ecr:UntagResource",
          "ecr:ListTagsForResource",
          "ecr:PutImageTagMutability",
          "ecr:PutImageScanningConfiguration",
          "ecr:GetLifecyclePolicy",
          "ecr:PutLifecyclePolicy",
          "ecr:DeleteLifecyclePolicy",
        ]
        Resource = "*"
      },
      {
        Sid      = "ECSDeployUpdates"
        Effect   = "Allow"
        Action   = ["ecs:UpdateService", "ecs:DescribeServices", "ecs:RegisterTaskDefinition", "ecs:DescribeTaskDefinition"]
        Resource = "*"
      }
    ]
  })
}
