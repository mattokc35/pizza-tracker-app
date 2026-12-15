# One-time AWS bootstrap for GitHub Actions OIDC

Terraform itself needs an IAM role to assume before it can create any AWS
resources — including the GitHub OIDC identity provider and the
Terraform-state S3 bucket/DynamoDB lock table it depends on. That first
role can't be created by CI (nothing exists yet for CI to assume), so
there is one unavoidable manual step: **you** run a handful of AWS CLI
commands once, using your own real AWS credentials (e.g. an IAM user or
your root/admin session via `aws configure`). After this, every
subsequent `terraform plan`/`apply` and every deploy runs entirely in
GitHub Actions via OIDC — **no AWS access keys are ever stored in GitHub
secrets, this repo, or handed to any coding session.**

Run these from the repo root, with the AWS CLI configured against the
AWS account you want this project to live in.

## 1. Create the GitHub OIDC identity provider (skip if it already exists)

Most accounts only need this once, ever, regardless of how many repos
use GitHub Actions + OIDC against it. Check first:

```bash
aws iam list-open-id-connect-providers
```

If you don't see one for `token.actions.githubusercontent.com`, create
it:

```bash
aws iam create-open-id-connect-provider \
  --url https://token.actions.githubusercontent.com \
  --client-id-list sts.amazonaws.com \
  --thumbprint-list 6938fd4d98bab03faadb97b34396831e3780aea1
```

(That thumbprint is GitHub's current OIDC root CA thumbprint. AWS no
longer requires exact thumbprint matches for `token.actions.githubusercontent.com`
specifically — see [AWS's OIDC docs](https://docs.github.com/en/actions/deployment/security-hardening-your-deployments/configuring-openid-connect-in-amazon-web-services) if `create-open-id-connect-provider` rejects it; the value above is safe to pass regardless.)

## 2. Create a one-time bootstrap IAM role for Terraform's state backend

This role only needs enough permission to create the S3 state bucket and
DynamoDB lock table (`terraform/bootstrap`) and then the full deploy role
(`terraform/global`'s `oidc_iam` module) — after that, `terraform/global`
re-creates an equivalent (or the same) role declaratively and CI takes
over for everything else.

```bash
cat > /tmp/trust-policy.json <<'EOF'
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::<YOUR_ACCOUNT_ID>:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
        },
        "StringLike": {
          "token.actions.githubusercontent.com:sub": "repo:mattokc35/pizza-tracker-app:*"
        }
      }
    }
  ]
}
EOF

aws iam create-role \
  --role-name pizza-tracker-github-deploy \
  --assume-role-policy-document file:///tmp/trust-policy.json

aws iam attach-role-policy \
  --role-name pizza-tracker-github-deploy \
  --policy-arn arn:aws:iam::aws:policy/AdministratorAccess
```

> The `AdministratorAccess` attachment above is intentionally broad and
> temporary — it exists only so the very first `terraform apply` (which
> creates `terraform/bootstrap`'s S3/DynamoDB resources, and then
> `terraform/global`'s `oidc_iam` module, which defines this same role's
> *real*, narrower, Terraform-managed policy) can succeed. Once
> `terraform/global` has been applied at least once, its
> `aws_iam_role_policy` on this same role name replaces this manual
> attachment with the scoped policy checked into
> `terraform/modules/oidc_iam/main.tf` — detach the AdministratorAccess
> policy at that point:
>
> ```bash
> aws iam detach-role-policy \
>   --role-name pizza-tracker-github-deploy \
>   --policy-arn arn:aws:iam::aws:policy/AdministratorAccess
> ```

Note the role ARN (`aws iam get-role --role-name pizza-tracker-github-deploy --query Role.Arn`) — every workflow's `role-to-assume` input needs it; it's not a secret and can be stored as a plain (non-secret) repository variable (`AWS_DEPLOY_ROLE_ARN`) under **Settings → Secrets and variables → Actions → Variables**.

## 3. Bootstrap the Terraform state backend

With the role above assumable by CI, run `terraform/bootstrap` locally
once (still with your own credentials — this is the config that creates
the S3 bucket + DynamoDB table Terraform's S3 backend needs to exist
*before* `terraform/global`/`terraform/environments` can use it):

```bash
cd terraform/bootstrap
terraform init
terraform apply   # creates the state bucket + lock table
```

The state bucket's name is `<state_bucket_name var>-<your AWS account ID>`
(default: `pizza-tracker-terraform-state-<account-id>`) — the account ID
suffix is required because S3 bucket names must be globally unique across
*all* AWS accounts, not just yours, and the unsuffixed name is almost
certainly already taken by someone else. Get the exact value with:

```bash
terraform output -raw state_bucket_name
```

Note the `lock_table_name` output too — its value matches the
`lock_table_name` variable default already wired into
`terraform/global/variables.tf` and `terraform/environments/variables.tf`,
so it needs no further config unless you changed it. The `state_bucket_name`
output, however, is account-specific (see above) and must be copied into
each `backend*.hcl` file below.

## 4. Apply the global layer once, to adopt the real OIDC role into Terraform

```bash
cd terraform/global
cp backend.hcl.example backend.hcl   # fill in your actual state_bucket_name from step 3
terraform init -backend-config=backend.hcl
terraform import module.oidc_iam.aws_iam_role.deploy pizza-tracker-github-deploy
terraform apply
```

The `terraform import` line adopts the role you created by hand in step
2 into Terraform's state, so `terraform apply` updates it in place
(attaching the real scoped policy, see step 2's note) instead of trying
to create a duplicate role.

From this point forward, everything (`terraform/global`,
`terraform/environments/*`, and every CI deploy) runs via
`.github/workflows/*.yml` using `AWS_DEPLOY_ROLE_ARN` + OIDC — no further
manual AWS CLI steps or stored credentials are required.
