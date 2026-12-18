# Week 6 · Serverless order and delivery service

Onward Logistics wants customers to place orders, riders to hear about them at once, and customers to be told when their order is delivered, with a photo as proof. Every part is serverless and talks to the others only through events.

![Overview](architecture/01-overview.png)

## Contents

| Folder | What is in it |
|--------|---------------|
| [architecture/](architecture/) | The four architecture diagrams and their source |

## Environments

| Environment | Region | Stack | State |
|-------------|--------|-------|-------|
| test | eu-west-1 | `onward-test-orders` | deployed |
| prod | eu-central-1 | `onward-prod-orders` | same template, deployable with no edits, not deployed |

No credentials, passwords or tokens are kept in this repository.
