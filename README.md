# Week 6 · Serverless order and delivery service

Onward Logistics wants customers to place orders, riders to hear about them at once, and customers to be told when their order is delivered, with a photo as proof. Every part is serverless and talks to the others only through events.

![Overview](architecture/01-overview.png)

## Contents

| Folder | What is in it |
|--------|---------------|
| [architecture/](architecture/) | The four architecture diagrams and their source |
| [docs/](docs/) | The discovery report |
| [template.yaml](template.yaml) | The one SAM template for every resource |
| [samconfig.toml](samconfig.toml) | Deploy settings for test and prod |
| [src/](src/) | Lambda functions (Python 3.12), one folder each |
| [.github/workflows/pipeline.yaml](.github/workflows/pipeline.yaml) | The SAM pipeline |

## Environments

| Environment | Region | Stack | State |
|-------------|--------|-------|-------|
| test | eu-west-1 | `onward-test-orders` | deployed by the pipeline on every push to `main` |
| prod | eu-central-1 | `onward-prod-orders` | same template, deployable with no edits, not deployed |

## How it is deployed

Every push to `main` runs [the pipeline](.github/workflows/pipeline.yaml): it validates and builds the template once, then deploys that build to test. Production uses the same build and only runs when started by hand (Actions → pipeline → Run workflow → `deploy_prod`). Only `Env` and the Region change between the two.

GitHub signs in to AWS over OIDC, so no AWS keys are stored in GitHub or in this repository. The roles and artifact buckets come from `sam pipeline bootstrap`, run once per stage:

```bash
sam pipeline bootstrap --stage test --region eu-west-1 --permissions-provider oidc \
  --oidc-provider github-actions --cicd-provider github-actions \
  --oidc-provider-url https://token.actions.githubusercontent.com --oidc-client-id sts.amazonaws.com \
  --github-org ghaby27 --github-repo week6-aws-lab-serverless-orders --deployment-branch main
```

This repository uses GitHub's immutable OIDC subject (owner and repository IDs included), so after bootstrapping, each pipeline stack's `SubjectClaim` parameter is set to `repo:ghaby27@332540436/week6-aws-lab-serverless-orders@1501578352:ref:refs/heads/main`.

Before the first deploy in a Region, store the two email addresses in SSM Parameter Store there. The template reads them at deploy time, so they never appear in the repository:

```bash
aws ssm put-parameter --region eu-west-1 --type String --name /onward/orders/sender-email --value <address>
aws ssm put-parameter --region eu-west-1 --type String --name /onward/orders/alarm-email --value <address>
```

No credentials, passwords or tokens are kept in this repository.
