from event_guardian.streaming.topics import all_topics

if __name__ == "__main__":
    print("Create these Redpanda topics if needed:")
    for topic in all_topics():
        print(topic)
