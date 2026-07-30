package metrics

import "testing"

func TestEncodeDimensions_StableOrder(t *testing.T) {
	got := encodeDimensions(map[string]string{
		"Producer":  "order-service",
		"EventType": "order_created",
		"Severity":  "high",
	})
	want := "EventType=order_created|Producer=order-service|Severity=high"
	if got != want {
		t.Fatalf("encodeDimensions mismatch: got %q want %q", got, want)
	}
}

func TestEncodeDimensions_Empty(t *testing.T) {
	if got := encodeDimensions(nil); got != "" {
		t.Fatalf("expected empty string for nil dims, got %q", got)
	}
	if got := encodeDimensions(map[string]string{}); got != "" {
		t.Fatalf("expected empty string for empty dims, got %q", got)
	}
}

func TestBuildDimensions_SortedAndComplete(t *testing.T) {
	got := buildDimensions(map[string]string{
		"Producer":  "order-service",
		"EventType": "order_created",
	})
	if len(got) != 2 {
		t.Fatalf("expected 2 dimensions, got %d", len(got))
	}
	if *got[0].Name != "EventType" || *got[0].Value != "order_created" {
		t.Fatalf("expected first dim EventType=order_created, got %s=%s", *got[0].Name, *got[0].Value)
	}
	if *got[1].Name != "Producer" || *got[1].Value != "order-service" {
		t.Fatalf("expected second dim Producer=order-service, got %s=%s", *got[1].Name, *got[1].Value)
	}
}
