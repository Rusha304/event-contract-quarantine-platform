package validator

import (
	"encoding/json"
	"os"
	"path/filepath"
	"runtime"
	"testing"
)

func projectRoot() string {
	_, file, _, _ := runtime.Caller(0)
	return filepath.Join(filepath.Dir(file), "..", "..", "..")
}

func loadContractFile(t *testing.T, name string) json.RawMessage {
	t.Helper()
	path := filepath.Join(projectRoot(), "examples", "contracts", name)
	data, err := os.ReadFile(path)
	if err != nil {
		path = filepath.Join(filepath.Dir(path), "..", "..", "testdata", name)
		data, err = os.ReadFile(path)
		if err != nil {
			t.Fatalf("read contract file %s: %v", name, err)
		}
	}
	return data
}

func TestValidateOrderCreatedValid(t *testing.T) {
	schema := loadContractFile(t, "order_created_v1.json")
	v := New()
	err := v.LoadSchemas([]SchemaInput{{
		ContractVersionID: "cv_test123",
		EventType:         "order_created",
		Version:           "1.0",
		SchemaJSON:        schema,
	}})
	if err != nil {
		t.Fatalf("LoadSchemas: %v", err)
	}

	payload := map[string]any{
		"event_type":    "order_created",
		"event_version": "1.0",
		"order_id":      "ord_12345",
		"user_id":       "user_67890",
		"amount":        149.99,
		"currency":      "USD",
		"created_at":    "2026-07-03T12:00:00Z",
		"items": []map[string]any{
			{"sku": "sku_1", "quantity": 2},
		},
	}

	result := v.Validate("order_created", "1.0", payload)
	if !result.Valid {
		t.Errorf("expected valid, got errors: %+v", result.Errors)
	}
	if result.ContractVersionID != "cv_test123" {
		t.Errorf("expected contract version id cv_test123, got %s", result.ContractVersionID)
	}
}

func TestValidateOrderCreatedInvalidAmount(t *testing.T) {
	schema := loadContractFile(t, "order_created_v1.json")
	v := New()
	if err := v.LoadSchemas([]SchemaInput{{
		ContractVersionID: "cv_test123",
		EventType:         "order_created",
		Version:           "1.0",
		SchemaJSON:        schema,
	}}); err != nil {
		t.Fatalf("LoadSchemas: %v", err)
	}

	payload := map[string]any{
		"event_type":    "order_created",
		"event_version": "1.0",
		"order_id":      "ord_12345",
		"user_id":       "user_67890",
		"amount":        "149.99 dollars",
		"currency":      "USD",
		"created_at":    "2026-07-03T12:00:00Z",
		"items": []map[string]any{
			{"sku": "sku_1", "quantity": 2},
		},
	}

	result := v.Validate("order_created", "1.0", payload)
	if result.Valid {
		t.Error("expected invalid, got valid")
	}
	if len(result.Errors) == 0 {
		t.Error("expected validation errors, got none")
	}
	if !result.SchemaFound {
		t.Error("expected SchemaFound=true")
	}

	foundAmountError := false
	for _, e := range result.Errors {
		if e.Path == "/amount" {
			foundAmountError = true
		}
	}
	if !foundAmountError {
		t.Errorf("expected error on /amount, got: %+v", result.Errors)
	}
}

func TestValidateUserRegisteredValid(t *testing.T) {
	schema := loadContractFile(t, "user_registered_v1.json")
	v := New()
	if err := v.LoadSchemas([]SchemaInput{{
		ContractVersionID: "cv_user001",
		EventType:         "user_registered",
		Version:           "1.0",
		SchemaJSON:        schema,
	}}); err != nil {
		t.Fatalf("LoadSchemas: %v", err)
	}

	payload := map[string]any{
		"event_type":    "user_registered",
		"event_version": "1.0",
		"user_id":       "user_123",
		"email":         "user@example.com",
		"country":       "US",
		"registered_at": "2026-07-03T12:05:00Z",
	}

	result := v.Validate("user_registered", "1.0", payload)
	if !result.Valid {
		t.Errorf("expected valid, got errors: %+v", result.Errors)
	}
}

func TestValidateUserRegisteredInvalidEmail(t *testing.T) {
	schema := loadContractFile(t, "user_registered_v1.json")
	v := New()
	if err := v.LoadSchemas([]SchemaInput{{
		ContractVersionID: "cv_user001",
		EventType:         "user_registered",
		Version:           "1.0",
		SchemaJSON:        schema,
	}}); err != nil {
		t.Fatalf("LoadSchemas: %v", err)
	}

	payload := map[string]any{
		"event_type":    "user_registered",
		"event_version": "1.0",
		"user_id":       "user_123",
		"email":         "not-an-email",
		"country":       "US",
		"registered_at": "2026-07-03T12:05:00Z",
	}

	result := v.Validate("user_registered", "1.0", payload)
	if result.Valid {
		t.Error("expected invalid, got valid")
	}
	if len(result.Errors) == 0 {
		t.Error("expected validation errors, got none")
	}
}

func TestValidateNoSchemaFound(t *testing.T) {
	v := New()
	payload := map[string]any{"event_type": "nonexistent", "event_version": "1.0"}
	result := v.Validate("nonexistent", "1.0", payload)
	if result.Valid {
		t.Error("expected invalid when no schema, got valid")
	}
	if result.SchemaFound {
		t.Error("expected SchemaFound=false")
	}
}

func TestValidateMissingRequiredField(t *testing.T) {
	schema := loadContractFile(t, "order_created_v1.json")
	v := New()
	if err := v.LoadSchemas([]SchemaInput{{
		ContractVersionID: "cv_test123",
		EventType:         "order_created",
		Version:           "1.0",
		SchemaJSON:        schema,
	}}); err != nil {
		t.Fatalf("LoadSchemas: %v", err)
	}

	payload := map[string]any{
		"event_type":    "order_created",
		"event_version": "1.0",
		"order_id":      "ord_12345",
	}

	result := v.Validate("order_created", "1.0", payload)
	if result.Valid {
		t.Error("expected invalid, got valid")
	}
	if len(result.Errors) == 0 {
		t.Error("expected validation errors for missing required fields")
	}
}

func TestSchemaCount(t *testing.T) {
	v := New()
	if v.SchemaCount() != 0 {
		t.Errorf("expected 0 schemas initially, got %d", v.SchemaCount())
	}

	schema := loadContractFile(t, "order_created_v1.json")
	if err := v.LoadSchemas([]SchemaInput{{
		ContractVersionID: "cv_test123",
		EventType:         "order_created",
		Version:           "1.0",
		SchemaJSON:        schema,
	}}); err != nil {
		t.Fatalf("LoadSchemas: %v", err)
	}

	if v.SchemaCount() != 1 {
		t.Errorf("expected 1 schema, got %d", v.SchemaCount())
	}
}

func TestMultipleSchemas(t *testing.T) {
	v := New()

	orderSchema := loadContractFile(t, "order_created_v1.json")
	userSchema := loadContractFile(t, "user_registered_v1.json")

	if err := v.LoadSchemas([]SchemaInput{
		{ContractVersionID: "cv_order", EventType: "order_created", Version: "1.0", SchemaJSON: orderSchema},
		{ContractVersionID: "cv_user", EventType: "user_registered", Version: "1.0", SchemaJSON: userSchema},
	}); err != nil {
		t.Fatalf("LoadSchemas: %v", err)
	}

	if v.SchemaCount() != 2 {
		t.Errorf("expected 2 schemas, got %d", v.SchemaCount())
	}

	orderPayload := map[string]any{
		"event_type":    "order_created",
		"event_version": "1.0",
		"order_id":      "ord_12345",
		"user_id":       "user_67890",
		"amount":        149.99,
		"currency":      "USD",
		"created_at":    "2026-07-03T12:00:00Z",
		"items":         []map[string]any{{"sku": "sku_1", "quantity": 2}},
	}
	r1 := v.Validate("order_created", "1.0", orderPayload)
	if !r1.Valid {
		t.Errorf("order_created should be valid: %+v", r1.Errors)
	}
	if r1.ContractVersionID != "cv_order" {
		t.Errorf("expected cv_order, got %s", r1.ContractVersionID)
	}

	userPayload := map[string]any{
		"event_type":    "user_registered",
		"event_version": "1.0",
		"user_id":       "user_123",
		"email":         "user@example.com",
		"country":       "US",
		"registered_at": "2026-07-03T12:05:00Z",
	}
	r2 := v.Validate("user_registered", "1.0", userPayload)
	if !r2.Valid {
		t.Errorf("user_registered should be valid: %+v", r2.Errors)
	}
	if r2.ContractVersionID != "cv_user" {
		t.Errorf("expected cv_user, got %s", r2.ContractVersionID)
	}
}
