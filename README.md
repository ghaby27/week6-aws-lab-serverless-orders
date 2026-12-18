# Week 6 · Serverless order and delivery service

Onward Logistics wants customers to place orders, riders to hear about them at once, and customers to be told when their order is delivered, with a photo as proof. Every part is serverless and talks to the others only through events.

![Overview](architecture/01-overview.png)

## Contents

| Path | What is in it |
|------|---------------|
| [architecture/](architecture/) | The four architecture diagrams and their source |
| [docs/](docs/) | The discovery report |
| [template.yaml](template.yaml) | The one SAM template for every resource of the service |
| [src/](src/) | Lambda functions (Python 3.12), one folder each, and the shared layer |
| [frontend/](frontend/) | The web app for customers and riders (plain HTML and JavaScript) |
| [tests/](tests/) | Unit tests |
| [codepipeline.yaml](codepipeline.yaml), [pipeline/](pipeline/) | The release pipeline (AWS CodePipeline) and its build steps |
| [scripts/seed_riders.py](scripts/seed_riders.py) | Creates rider accounts |
| [samconfig.toml](samconfig.toml) | Settings for deploying by hand |

## Environments

| Environment | Region | Stack | State |
|-------------|--------|-------|-------|
| test | eu-west-1 | `onward-test-orders` | deployed by the pipeline on every push to `main` |
| prod | eu-central-1 | `onward-prod-orders` | in the pipeline, switched off: not deployed |

Only the `Env` parameter and the Region differ between the two.

## How it is released

GitHub only holds the code. The release runs in AWS, in a CodePipeline generated with `sam pipeline init` (AWS CodePipeline, two-stage template) and adapted. On every push to `main`:

1. **Source**: the pipeline pulls `main` through a CodeConnections link, approved once in the console. No GitHub token exists.
2. **UpdatePipeline**: the pipeline applies [codepipeline.yaml](codepipeline.yaml) to itself, so its own definition lives in this repository.
3. **UnitTest**: unit tests and `sam validate --lint`. Nothing goes further if they fail.
4. **BuildAndPackage**: `sam build` once, then `sam package` uploads the code to each environment's artifacts bucket.
5. **DeployTest**: CloudFormation deploys the packaged template to test, then the site in `frontend/` is published to that stack's Amplify app with a `config.js` written from the stack's outputs.
6. **DeployProd**: the same package and steps for production. The way into this stage is closed (`DisableInboundStageTransitions` in [codepipeline.yaml](codepipeline.yaml)), so production is not deployed. Removing that entry switches it on.

The artifacts buckets and the roles CloudFormation deploys with come from `sam pipeline bootstrap`, one stack per environment. Their pipeline execution roles trust only the pipeline's CodeBuild role. Their names, and the repository, are kept in SSM Parameter Store under `/onward/pipeline/`, so nothing account-specific is written in this repository.

The pipeline itself is created once, by hand, in the pipeline Region:

```bash
sam deploy -t codepipeline.yaml --stack-name onward-pipeline \
  --capabilities CAPABILITY_IAM CAPABILITY_NAMED_IAM --region <pipeline-region>
```

[ci.yml](.github/workflows/ci.yml) runs the same unit tests and build on pull requests. It has no access to AWS.

## Before the first deploy in a Region

Store the two email addresses in SSM Parameter Store there. The template reads them at deploy time, so they never appear in the repository:

```bash
aws ssm put-parameter --region <region> --type String --name /onward/orders/sender-email --value <address>
aws ssm put-parameter --region <region> --type String --name /onward/orders/alarm-email --value <address>
```

## Riders

Riders cannot sign themselves up. Create them with [scripts/seed_riders.py](scripts/seed_riders.py): Cognito emails each rider a temporary password, and the script never sees or stores one.

```bash
python scripts/seed_riders.py <rider-email> [<rider-email> ...] --stack onward-test-orders --region eu-west-1
```

No credentials, passwords or tokens are kept in this repository.
