package metrics

import (
	"context"
	"log/slog"
	"sort"
	"strings"
	"sync"
	"time"

	"github.com/aws/aws-sdk-go-v2/aws"
	awsconfig "github.com/aws/aws-sdk-go-v2/config"
	"github.com/aws/aws-sdk-go-v2/service/cloudwatch"
	cwtypes "github.com/aws/aws-sdk-go-v2/service/cloudwatch/types"
)

// counterKey identifies a unique (metric, dimensions) time series.
type counterKey struct {
	name       string
	dimensions string // encoded "k1=v1|k2=v2" sorted for stability
}

type Emitter struct {
	client    *cloudwatch.Client
	namespace string
	logger    *slog.Logger

	mu       sync.Mutex
	counters map[counterKey]float64
	dims     map[counterKey][]cwtypes.Dimension
}

func New(ctx context.Context, region, endpointURL, namespace string, logger *slog.Logger) (*Emitter, error) {
	opts := []func(*awsconfig.LoadOptions) error{
		awsconfig.WithRegion(region),
	}

	cfg, err := awsconfig.LoadDefaultConfig(ctx, opts...)
	if err != nil {
		return nil, err
	}

	var cwOpts []func(*cloudwatch.Options)
	if endpointURL != "" {
		cwOpts = append(cwOpts, func(o *cloudwatch.Options) {
			o.BaseEndpoint = aws.String(endpointURL)
		})
	}

	client := cloudwatch.NewFromConfig(cfg, cwOpts...)

	return &Emitter{
		client:    client,
		namespace: namespace,
		logger:    logger,
		counters:  make(map[counterKey]float64),
		dims:      make(map[counterKey][]cwtypes.Dimension),
	}, nil
}

// Count increments the metric with no dimensions.
func (e *Emitter) Count(name string, value float64) {
	e.CountWith(name, value, nil)
}

// CountWith increments a metric with a set of dimensions (may be nil/empty).
func (e *Emitter) CountWith(name string, value float64, dimensions map[string]string) {
	key := counterKey{name: name, dimensions: encodeDimensions(dimensions)}
	e.mu.Lock()
	e.counters[key] += value
	if _, seen := e.dims[key]; !seen {
		e.dims[key] = buildDimensions(dimensions)
	}
	e.mu.Unlock()
}

func (e *Emitter) FlushLoop(ctx context.Context, interval time.Duration) {
	ticker := time.NewTicker(interval)
	defer ticker.Stop()
	for {
		select {
		case <-ctx.Done():
			e.flush(context.Background())
			return
		case <-ticker.C:
			e.flush(ctx)
		}
	}
}

func (e *Emitter) flush(ctx context.Context) {
	e.mu.Lock()
	snapshot := make(map[counterKey]float64, len(e.counters))
	dimSnapshot := make(map[counterKey][]cwtypes.Dimension, len(e.dims))
	for k, v := range e.counters {
		snapshot[k] = v
		dimSnapshot[k] = e.dims[k]
	}
	e.counters = make(map[counterKey]float64)
	e.dims = make(map[counterKey][]cwtypes.Dimension)
	e.mu.Unlock()

	if len(snapshot) == 0 {
		return
	}

	now := time.Now()
	var data []cwtypes.MetricDatum
	for key, value := range snapshot {
		datum := cwtypes.MetricDatum{
			MetricName: aws.String(key.name),
			Value:      aws.Float64(value),
			Timestamp:  &now,
			Unit:       cwtypes.StandardUnitCount,
		}
		if d := dimSnapshot[key]; len(d) > 0 {
			datum.Dimensions = d
		}
		data = append(data, datum)
	}

	_, err := e.client.PutMetricData(ctx, &cloudwatch.PutMetricDataInput{
		Namespace:  aws.String(e.namespace),
		MetricData: data,
	})
	if err != nil {
		e.logger.Error("cloudwatch put metrics failed", "err", err)
	} else {
		e.logger.Debug("flushed cloudwatch metrics", "count", len(data))
	}
}

func encodeDimensions(dimensions map[string]string) string {
	if len(dimensions) == 0 {
		return ""
	}
	keys := make([]string, 0, len(dimensions))
	for k := range dimensions {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	var b strings.Builder
	for i, k := range keys {
		if i > 0 {
			b.WriteByte('|')
		}
		b.WriteString(k)
		b.WriteByte('=')
		b.WriteString(dimensions[k])
	}
	return b.String()
}

func buildDimensions(dimensions map[string]string) []cwtypes.Dimension {
	if len(dimensions) == 0 {
		return nil
	}
	keys := make([]string, 0, len(dimensions))
	for k := range dimensions {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	out := make([]cwtypes.Dimension, 0, len(keys))
	for _, k := range keys {
		v := dimensions[k]
		out = append(out, cwtypes.Dimension{
			Name:  aws.String(k),
			Value: aws.String(v),
		})
	}
	return out
}
