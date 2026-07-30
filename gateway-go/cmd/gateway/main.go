package main

import (
	"context"
	"encoding/json"
	"log/slog"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"

	"github.com/event-contract-guardian/gateway-go/internal/config"
	"github.com/event-contract-guardian/gateway-go/internal/consumer"
	"github.com/event-contract-guardian/gateway-go/internal/health"
	"github.com/event-contract-guardian/gateway-go/internal/metrics"
	"github.com/event-contract-guardian/gateway-go/internal/store"
	"github.com/event-contract-guardian/gateway-go/internal/validator"
)

func main() {
	cfg := config.Load()

	logLevel := slog.LevelInfo
	switch cfg.LogLevel {
	case "debug":
		logLevel = slog.LevelDebug
	case "warn":
		logLevel = slog.LevelWarn
	case "error":
		logLevel = slog.LevelError
	}
	logger := slog.New(slog.NewJSONHandler(os.Stdout, &slog.HandlerOptions{Level: logLevel}))
	slog.SetDefault(logger)

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	logger.Info("starting gateway", "brokers", cfg.KafkaBrokers, "topic", cfg.KafkaConsumeTopic)

	db, err := store.New(ctx, cfg.DatabaseURL)
	if err != nil {
		logger.Error("failed to connect to postgres", "err", err)
		os.Exit(1)
	}
	defer db.Close()
	logger.Info("connected to postgres")

	met, err := metrics.New(ctx, cfg.AWSRegion, cfg.AWSEndpointURL, cfg.CloudWatchNamespace, logger)
	if err != nil {
		logger.Error("failed to create metrics emitter", "err", err)
		os.Exit(1)
	}

	v := validator.New()
	if err := loadSchemas(ctx, db, v, logger); err != nil {
		logger.Error("initial schema load failed", "err", err)
		os.Exit(1)
	}

	cons, err := consumer.New(ctx, consumer.Deps{
		Store:        db,
		Validator:    v,
		Metrics:      met,
		Brokers:      cfg.KafkaBrokers,
		ConsumeTopic: cfg.KafkaConsumeTopic,
		GroupID:      cfg.KafkaConsumerGroup,
		ValidPrefix:  cfg.KafkaValidPrefix,
		Logger:       logger,
	})
	if err != nil {
		logger.Error("failed to create kafka consumer", "err", err)
		os.Exit(1)
	}
	defer cons.Close()

	healthSrv := health.NewServer(cfg.HealthPort, db, cons, logger)
	healthSrv.SetReady(true)

	go func() {
		if err := healthSrv.ListenAndServe(); err != nil && err != http.ErrServerClosed {
			logger.Error("health server error", "err", err)
		}
	}()

	go met.FlushLoop(ctx, cfg.MetricFlushInterval)

	go schemaRefreshLoop(ctx, db, v, logger, cfg.SchemaRefreshInterval)

	logger.Info("gateway fully initialized, consuming events")
	if err := cons.Run(ctx); err != nil && ctx.Err() == nil {
		logger.Error("consumer run error", "err", err)
		os.Exit(1)
	}

	shutCtx, shutCancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer shutCancel()
	healthSrv.Shutdown(shutCtx)
	logger.Info("gateway shut down gracefully")
}

func loadSchemas(ctx context.Context, db *store.Store, v *validator.Validator, logger *slog.Logger) error {
	schemas, err := db.LoadActiveSchemas(ctx)
	if err != nil {
		return err
	}

	var inputs []validator.SchemaInput
	for _, s := range schemas {
		inputs = append(inputs, validator.SchemaInput{
			ContractVersionID: s.ContractVersionID,
			EventType:         s.EventType,
			Version:           s.Version,
			SchemaJSON:        json.RawMessage(s.SchemaJSON),
		})
	}

	if err := v.LoadSchemas(inputs); err != nil {
		return err
	}
	logger.Info("loaded schemas", "count", v.SchemaCount())
	return nil
}

func schemaRefreshLoop(ctx context.Context, db *store.Store, v *validator.Validator, logger *slog.Logger, interval time.Duration) {
	ticker := time.NewTicker(interval)
	defer ticker.Stop()
	for {
		select {
		case <-ctx.Done():
			return
		case <-ticker.C:
			if err := loadSchemas(ctx, db, v, logger); err != nil {
				logger.Error("schema refresh failed", "err", err)
			}
		}
	}
}
