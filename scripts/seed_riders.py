"""Create rider accounts. Riders cannot sign themselves up; Onward runs this.

    python scripts/seed_riders.py rider1@example.com rider2@example.com \
        --stack onward-test-orders --region eu-west-1 --profile onward-logistics

For each address it:
  1. creates the Cognito user. Cognito generates a temporary password and
     emails it to the rider, who sets their own at first sign-in. No password
     is chosen, printed or stored by this script or this repository.
  2. adds the user to the "riders" group.
  3. subscribes the address to the riders topic. AWS emails a confirmation
     link; once the rider clicks it they get every new-order email.

Running it again for the same address is safe: each step is skipped if done.
"""
import argparse

import boto3


def outputs(cfn, stack):
    result = cfn.describe_stacks(StackName=stack)["Stacks"][0]["Outputs"]
    return {o["OutputKey"]: o["OutputValue"] for o in result}


def seed(email, pool_id, topic_arn, cognito, sns):
    try:
        cognito.admin_create_user(
            UserPoolId=pool_id,
            Username=email,
            UserAttributes=[
                {"Name": "email", "Value": email},
                {"Name": "email_verified", "Value": "true"},
            ],
            DesiredDeliveryMediums=["EMAIL"],
        )
        print(f"{email}: account created, temporary password emailed by Cognito")
    except cognito.exceptions.UsernameExistsException:
        print(f"{email}: account already exists")

    cognito.admin_add_user_to_group(UserPoolId=pool_id, Username=email, GroupName="riders")
    print(f"{email}: in the riders group")

    existing = {
        s["Endpoint"]
        for page in sns.get_paginator("list_subscriptions_by_topic").paginate(TopicArn=topic_arn)
        for s in page["Subscriptions"]
    }
    if email in existing:
        print(f"{email}: already subscribed to rider alerts")
    else:
        sns.subscribe(TopicArn=topic_arn, Protocol="email", Endpoint=email)
        print(f"{email}: subscription confirmation emailed")


def main():
    parser = argparse.ArgumentParser(description="Create Onward rider accounts")
    parser.add_argument("emails", nargs="+", help="rider email addresses")
    parser.add_argument("--stack", default="onward-test-orders")
    parser.add_argument("--region", default="eu-west-1")
    parser.add_argument("--profile", default=None)
    args = parser.parse_args()

    session = boto3.Session(profile_name=args.profile, region_name=args.region)
    out = outputs(session.client("cloudformation"), args.stack)
    cognito, sns = session.client("cognito-idp"), session.client("sns")
    for email in args.emails:
        seed(email.strip().lower(), out["UserPoolId"], out["RidersTopicArn"], cognito, sns)


if __name__ == "__main__":
    main()
