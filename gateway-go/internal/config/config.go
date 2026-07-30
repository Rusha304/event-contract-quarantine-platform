package config

import (
	"os"
	"strconv"
	"strings"
	"time"
)

type Config struct {
	KafkaBrokers       []string
	KafkaConsumeTopic  string
	KafkaConsumerGroup string
	KafkaValidPrefix   string

	DatabaseURL string

	HealthPort int

	AWSRegion              string
	AWSEndpointURL         string
	CloudWatchNamespace    string
	MetricFlushInterval    time.Duration

	SchemaRefreshInterval  time.Duration

	LogLevel string
}

func Load() Config {
	return Config{
		KafkaBrokers:          strings.Split(envOr("REDPANDA_BOOTSTRAP_SERVERS", "localhost:19092"), ","),
		KafkaConsumeTopic:     envOr("KAFKA_CONSUME_TOPIC", "events.raw"),
		KafkaConsumerGroup:    envOr("KAFKA_CONSUMER_GROUP", "gateway-go"),
		KafkaValidPrefix:      envOr("KAFKA_VALID_TOPIC_PREFIX", "events.valid."),
		DatabaseURL:           envOr("DATABASE_URL", "postgres://event_guardian:event_guardian@localhost:5432/event_guardian"),
		HealthPort:            envOrInt("GATEWAY_HEALTH_PORT", 8081),
		AWSRegion:             envOr("AWS_REGION", "us-west-2"),
		AWSEndpointURL:        envOr("AWS_ENDPOINT_URL", ""),
		CloudWatchNamespace:   envOr("AWS_CLOUDWATCH_NAMESPACE", "EventContractGuardian"),
		MetricFlushInterval:   envOrDuration("METRIC_FLUSH_INTERVAL", 60*time.Second),
		SchemaRefreshInterval: envOrDuration("SCHEMA_REFRESH_INTERVAL", 30*time.Second),
		LogLevel:              envOr("LOG_LEVEL", "info"),
	}
}

func envOr(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}

func envOrInt(key string, fallback int) int {
	if v := os.Getenv(key); v != "" {
		if n, err := strconv.Atoi(v); err == nil {
			return n
		}
	}
	return fallback
}

func envOrDuration(key string, fallback time.Duration) time.Duration {
	if v := os.Getenv(key); v != "" {
		if d, err := time.ParseDuration(v); err == nil {
			return d
		}
	}
	return fallback
}
