from event_guardian.aws.sqs_quarantine import SQSService

if __name__ == "__main__":
    SQSService().purge()
    print("Purged LocalStack SQS queues.")
