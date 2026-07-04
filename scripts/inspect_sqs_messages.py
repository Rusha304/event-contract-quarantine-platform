import json

from event_guardian.aws.sqs_quarantine import SQSService

if __name__ == "__main__":
    print(json.dumps(SQSService().inspect_messages(), indent=2))
